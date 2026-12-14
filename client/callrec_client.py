"""CallRec Client - operator kompyuteri uchun (5-bosqich).

Ishga tushirish:
    callrec_client.py              - oddiy ish (birinchi marta ro'yxatdan o'tish oynasi chiqadi)
    callrec_client.py --register   - ro'yxatdan o'tish oynasini majburan ochish
    callrec_client.py --selftest 5 - 5 soniya yozib, MP3 ni navbatga emas, test papkasiga saqlash

Ma'lumotlar: C:\\ProgramData\\CallRec  (config.json, server.crt, queue\\, log\\)
"""
import argparse
import asyncio
import base64
import ctypes
import ctypes.wintypes as wt
import json
import logging
import logging.handlers
import os
import queue as queue_mod
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import warnings
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

VERSION = "0.6.2"
RATE = 16000
DATA = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "CallRec"
CONFIG = DATA / "config.json"
CERT = DATA / "server.crt"
QUEUE = DATA / "queue"
TMP = DATA / "tmp"
LOGDIR = DATA / "log"
HEARTBEAT_SEC = 30
RECONNECT_SEC = 5
RETRY_STEPS = [60, 300, 900]  # 1, 5, 15 daqiqa, keyin har soat (6-bosqich)
RETRY_HOURLY = 3600
# stop umuman kelmasa (ATS hodisasi yo'qolsa) yozuv shu chegarada to'xtatiladi
MAX_CALL_SEC = int(os.environ.get("CALLREC_MAX_CALL_SEC", 4 * 3600))
# uzilish paytida start yo'qolgan bo'lsa, qayta ulanganda shu yoshdan yosh qo'ng'iroq kech bo'lsa ham yoziladi
LATE_START_SEC = 600
MIN_WAV_BYTES = 100  # 44 bayt sarlavha; bundan kichik fayl - ovozsiz
SEEN = DATA / "calls_seen.txt"  # yozila boshlangan call_id lar (bir qo'ng'iroq ikki marta yozilmasligi uchun)
SEEN_KEEP = 500

log = logging.getLogger("callrec")


# ======================= umumiy =======================

def setup_logging(console=False):
    LOGDIR.mkdir(parents=True, exist_ok=True)
    h = logging.handlers.RotatingFileHandler(LOGDIR / "client.log", maxBytes=2_000_000, backupCount=5,
                                             encoding="utf-8")
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(threadName)s: %(message)s")
    h.setFormatter(fmt)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(h)
    if console and sys.stderr:  # --noconsole exe'da stderr yo'q
        c = logging.StreamHandler(); c.setFormatter(fmt); root.addHandler(c)


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


def find_ffmpeg() -> str:
    for p in (app_dir() / "ffmpeg.exe", app_dir() / "bin" / "ffmpeg.exe", DATA / "bin" / "ffmpeg.exe"):
        if p.is_file():
            return str(p)
    w = shutil.which("ffmpeg")
    if w:
        return w
    raise FileNotFoundError("ffmpeg.exe topilmadi")


NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW


# ======================= DPAPI (tokenni himoyalash) =======================

class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


_CRYPTPROTECT_UI_FORBIDDEN = 0x1
_CRYPTPROTECT_LOCAL_MACHINE = 0x4  # shu kompyuterdagi istalgan akkaunt o'qiy oladi (admin ro'yxatdan o'tkazadi)


def _blob(data: bytes):
    buf = ctypes.create_string_buffer(data, len(data))
    return _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def dpapi_protect(data: bytes) -> bytes:
    inp, _keep = _blob(data)
    out = _BLOB()
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(inp), "CallRec", None, None, None,
                                                  _CRYPTPROTECT_UI_FORBIDDEN | _CRYPTPROTECT_LOCAL_MACHINE,
                                                  ctypes.byref(out)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def dpapi_unprotect(data: bytes) -> bytes:
    inp, _keep = _blob(data)
    out = _BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(inp), None, None, None, None,
                                                    _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


# ======================= sozlamalar =======================

def load_config():
    if not CONFIG.is_file():
        return None
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    cfg["token"] = dpapi_unprotect(base64.b64decode(cfg.pop("token_dpapi"))).decode()
    return cfg


def save_config(server, operator_id, folder, full_name, ext, token):
    DATA.mkdir(parents=True, exist_ok=True)
    cfg = {"server": server, "operator_id": operator_id, "folder": folder, "full_name": full_name,
           "ext": ext, "registered_at": datetime.now().isoformat(timespec="seconds"),
           "token_dpapi": base64.b64encode(dpapi_protect(token.encode())).decode()}
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CONFIG)


def fetch_server_cert(server: str) -> Path:
    """Birinchi ulanishda server sertifikatini saqlab olamiz; keyin faqat unga ishonamiz."""
    u = urlparse(server)
    pem = ssl.get_server_certificate((u.hostname, u.port or 443), timeout=10)
    DATA.mkdir(parents=True, exist_ok=True)
    CERT.write_text(pem, encoding="ascii")
    return CERT


def ssl_ctx() -> ssl.SSLContext:
    return ssl.create_default_context(cafile=str(CERT))


# ======================= ro'yxatdan o'tish oynasi =======================

def registration_window(default_server="https://192.168.0.250") -> bool:
    import requests
    import tkinter as tk
    from tkinter import messagebox, ttk

    result = {"ok": False}
    root = tk.Tk()
    root.title("CallRec - ro'yxatdan o'tish")
    root.resizable(False, False)
    frm = ttk.Frame(root, padding=16)
    frm.grid()
    fields = {}
    rows = [("server", "Server manzili", default_server, False),
            ("full_name", "F.I.Sh. (shu nom bilan papka ochiladi)", "", False),
            ("ext", "ATS ichki raqami", "", False),
            ("admin_key", "Admin kaliti", "", True)]
    for i, (key, label, val, secret) in enumerate(rows):
        ttk.Label(frm, text=label).grid(row=i * 2, column=0, sticky="w", pady=(6 if i else 0, 0))
        e = ttk.Entry(frm, width=46, show="*" if secret else "")
        e.insert(0, val)
        e.grid(row=i * 2 + 1, column=0, sticky="we")
        fields[key] = e
    status = ttk.Label(frm, text=f"Kompyuter: {socket.gethostname()}", foreground="#555")
    status.grid(row=9, column=0, sticky="w", pady=(10, 0))

    def submit():
        v = {k: e.get().strip() for k, e in fields.items()}
        if not all(v.values()):
            messagebox.showwarning("CallRec", "Barcha maydonlarni to'ldiring."); return
        if not v["server"].startswith("https://"):
            v["server"] = "https://" + v["server"].split("://")[-1]
        btn.config(state="disabled"); status.config(text="Ulanmoqda..."); root.update()
        try:
            fetch_server_cert(v["server"])
            r = requests.post(v["server"] + "/api/register", timeout=15, verify=str(CERT), json={
                "full_name": v["full_name"], "ext": v["ext"], "computer_name": socket.gethostname(),
                "admin_key": v["admin_key"]})
            if r.status_code != 200:
                try:
                    detail = r.json().get("detail")
                except Exception:
                    detail = r.text[:200]
                raise RuntimeError(f"Server javobi {r.status_code}: {detail}")
            d = r.json()
            save_config(v["server"], d["operator_id"], d["folder"], v["full_name"], v["ext"], d["token"])
            log.info("ro'yxatdan o'tdi: operator_id=%s folder=%s", d["operator_id"], d["folder"])
            messagebox.showinfo("CallRec", f"Ro'yxatdan o'tdi.\nPapka: {d['folder']}")
            result["ok"] = True
            root.destroy()
        except Exception as e:
            log.exception("ro'yxatdan o'tishda xato")
            messagebox.showerror("CallRec", f"Xato: {e}")
            btn.config(state="normal"); status.config(text="")

    btn = ttk.Button(frm, text="Ro'yxatdan o'tish", command=submit)
    btn.grid(row=10, column=0, sticky="e", pady=(12, 0))
    root.bind("<Return>", lambda _e: submit())
    fields["full_name"].focus_set()
    root.mainloop()
    return result["ok"]


# ======================= ovoz yozish =======================

def _com_init():
    # soundcard (WASAPI) har bir oqimda COM talab qiladi
    try:
        ctypes.windll.ole32.CoInitializeEx(None, 0)
    except Exception:
        pass


class Recorder:
    """Ikki manbani alohida oqimda yozadi: chap=operator (mikrofon), o'ng=mijoz (dinamik loopback)."""

    def __init__(self):
        self.call_id = None
        self._stop = threading.Event()
        self._threads = []
        self.files = {}
        self.started = None

    @property
    def active(self):
        return self.call_id is not None

    def start(self, call_id: str):
        import soundcard as sc
        TMP.mkdir(parents=True, exist_ok=True)
        self.call_id, self.started = call_id, time.time()
        self._stop.clear()
        self.files = {"mic": TMP / f"{call_id}_mic.wav", "spk": TMP / f"{call_id}_spk.wav"}
        sources = {}
        try:
            sources["mic"] = sc.default_microphone()
        except Exception as e:
            log.error("mikrofon topilmadi: %s", e)
        try:
            sources["spk"] = sc.get_microphone(str(sc.default_speaker().name), include_loopback=True)
        except Exception as e:
            log.error("dinamik (loopback) topilmadi: %s", e)
        self._threads = []
        for key, dev in sources.items():
            t = threading.Thread(target=self._run, args=(dev, self.files[key]), name=f"rec-{key}", daemon=True)
            t.start()
            self._threads.append(t)
        log.info("yozish boshlandi: call=%s manbalar=%s", call_id, {k: v.name for k, v in sources.items()})

    def _run(self, dev, path: Path):
        import soundfile as sf
        _com_init()
        try:
            with sf.SoundFile(str(path), "w", RATE, 1, subtype="PCM_16") as f, \
                    dev.recorder(samplerate=RATE, channels=1, blocksize=RATE // 10) as rec:
                while not self._stop.is_set():
                    f.write(rec.record(numframes=RATE // 10))
        except Exception:
            log.exception("yozishda xato (%s)", path.name)

    def stop(self):
        """To'xtatadi va (call_id, {kalit: wav}) qaytaradi."""
        if not self.active:
            return None, {}
        self._stop.set()
        for t in self._threads:
            t.join(timeout=5)
        call_id, files = self.call_id, {}
        for k, p in self.files.items():
            if p.is_file() and p.stat().st_size > MIN_WAV_BYTES:
                files[k] = p
            else:
                try:
                    p.unlink(missing_ok=True)  # faqat sarlavhali bo'sh WAV qoldirilmaydi
                except OSError:
                    pass  # oqim hali yopmagan bo'lsa - keyingi ishga tushishda tozalanadi
        log.info("yozish tugadi: call=%s %.1f s", call_id, time.time() - self.started)
        self.call_id = None
        return call_id, files


def wav_duration(path: Path) -> float:
    import soundfile as sf
    try:
        return sf.info(str(path)).duration
    except Exception:
        return 0.0


def make_mp3(files: dict, out: Path):
    """mic -> chap, spk -> o'ng. Yo'q manba o'rniga jimlik. Uzunliklar tenglashtiriladi."""
    ff = find_ffmpeg()
    dur = max([wav_duration(p) for p in files.values()] + [0.1])
    args = [ff, "-y", "-loglevel", "error"]
    for key in ("mic", "spk"):
        if key in files:
            args += ["-i", str(files[key])]
        else:
            args += ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", f"anullsrc=r={RATE}:cl=mono"]
    args += ["-filter_complex", "[0:a]apad[l];[1:a]apad[r];[l][r]amerge=inputs=2[out]",
             "-map", "[out]", "-t", f"{dur:.2f}", "-ac", "2", "-ar", str(RATE),
             "-codec:a", "libmp3lame", "-b:a", "64k", "-f", "mp3", str(out)]
    subprocess.run(args, check=True, creationflags=NO_WINDOW, capture_output=True)


# ======================= navbat va yuklash =======================

class Uploader(threading.Thread):
    """queue\\ papkasidagi MP3 larni serverga yuklaydi. SHA-256 va hajm mos kelsagina o'chiradi."""

    def __init__(self, cfg):
        super().__init__(name="uploader", daemon=True)
        self.cfg = cfg
        self.wake = threading.Event()
        self.attempts = {}  # call_id -> (urinishlar soni, keyingi vaqt)

    def pending(self):
        return sorted(QUEUE.glob("*.mp3"))

    def run(self):
        import requests
        QUEUE.mkdir(parents=True, exist_ok=True)
        while True:
            now = time.time()
            for mp3 in self.pending():
                call_id = mp3.stem
                n, next_at = self.attempts.get(call_id, (0, 0))
                if now < next_at:
                    continue
                try:
                    self._upload(requests, mp3)
                    self.attempts.pop(call_id, None)
                except Exception as e:
                    delay = RETRY_STEPS[n] if n < len(RETRY_STEPS) else RETRY_HOURLY
                    self.attempts[call_id] = (n + 1, time.time() + delay)
                    log.warning("yuklab bo'lmadi %s (%s), %s s dan keyin qayta", call_id, e, delay)
            self.wake.wait(timeout=30)
            self.wake.clear()

    def _upload(self, requests, mp3: Path):
        import hashlib
        data = mp3.read_bytes()
        sha, size = hashlib.sha256(data).hexdigest(), len(data)
        r = requests.post(f"{self.cfg['server']}/api/calls/{mp3.stem}/upload", timeout=120,
                          verify=str(CERT), headers={"Authorization": f"Bearer {self.cfg['token']}"},
                          files={"file": (mp3.name, data, "audio/mpeg")})
        if r.status_code == 404:
            # server bu qo'ng'iroqni bilmaydi - o'chirmaymiz, alohida papkaga olamiz
            bad = QUEUE / "rejected"; bad.mkdir(exist_ok=True)
            mp3.replace(bad / mp3.name)
            raise RuntimeError("server 404: qo'ng'iroq topilmadi (rejected ga olindi)")
        if r.status_code == 409:
            # serverda bu qo'ng'iroq uchun boshqa fayl allaqachon bor - qayta urinish foydasiz
            bad = QUEUE / "rejected"; bad.mkdir(exist_ok=True)
            mp3.replace(bad / mp3.name)
            raise RuntimeError("server 409: boshqa fayl allaqachon saqlangan (rejected ga olindi)")
        r.raise_for_status()
        d = r.json()
        if d.get("sha256") != sha or int(d.get("size", -1)) != size:
            raise RuntimeError(f"tekshiruv mos emas: {d}")
        mp3.unlink()
        log.info("yuklandi: %s (%s bayt) -> %s", mp3.stem, size, d.get("file", "duplicate"))


# ======================= server bilan aloqa =======================

class Client:
    def __init__(self, cfg):
        self.cfg = cfg
        self.recorder = Recorder()
        self.uploader = Uploader(cfg)
        self.connected = False
        self.jobs = queue_mod.Queue()  # yozuvni MP3 ga o'girish navbati
        self.lock = threading.RLock()  # recorder'ni tarmoq va watchdog oqimlari birga boshqaradi
        self.seen = self._load_seen()  # shu kompyuterda yozila boshlangan qo'ng'iroqlar (kech start qilinmaydi)

    # --- yozilgan qo'ng'iroqlar ro'yxati ---
    @staticmethod
    def _load_seen():
        try:
            ids = SEEN.read_text(encoding="ascii").split()[-SEEN_KEEP:]
            SEEN.write_text("\n".join(ids) + "\n", encoding="ascii")
            return set(ids)
        except FileNotFoundError:
            return set()
        except Exception:
            log.exception("calls_seen.txt o'qilmadi")
            return set()

    def _start_recording(self, call_id):
        self.seen.add(call_id)
        try:
            DATA.mkdir(parents=True, exist_ok=True)
            with open(SEEN, "a", encoding="ascii") as f:
                f.write(call_id + "\n")
        except Exception:
            log.exception("calls_seen.txt ga yozilmadi")
        self.recorder.start(call_id)
        self.on_change = lambda: None

    # --- yozuvni qayta ishlash ---
    def _postprocess_loop(self):
        while True:
            call_id, files = self.jobs.get()
            try:
                if not files:
                    log.error("call=%s: ovoz fayli yo'q, o'tkazib yuborildi", call_id); continue
                QUEUE.mkdir(parents=True, exist_ok=True)
                part = QUEUE / f"{call_id}.mp3.part"
                make_mp3(files, part)
                part.replace(QUEUE / f"{call_id}.mp3")
                for p in files.values():
                    p.unlink(missing_ok=True)
                log.info("MP3 tayyor: %s", call_id)
                self.uploader.wake.set()
            except Exception:
                log.exception("MP3 ga o'girishda xato: %s (WAV fayllar tmp da qoldi)", call_id)
            finally:
                self.on_change()

    def _finish_current(self):
        call_id, files = self.recorder.stop()
        if call_id:
            self.jobs.put((call_id, files))

    def handle(self, msg: dict):
        cmd = msg.get("cmd")
        with self.lock:
            if cmd == "start":
                if self.recorder.active:
                    log.warning("yangi start keldi, oldingi yozuv yopiladi")
                    self._finish_current()
                self._start_recording(msg["call_id"])
            elif cmd == "stop":
                if self.recorder.active and msg.get("call_id") in (None, self.recorder.call_id):
                    self._finish_current()
            elif cmd == "hello":
                log.info("server: operator_id=%s folder=%s ochiq=%s", msg.get("operator_id"), msg.get("folder"),
                         len(msg.get("open_calls") or []))
                self._reconcile(msg.get("open_calls"))
        self.on_change()

    def _reconcile(self, open_calls):
        """Qayta ulanganda: uzilish paytida yo'qolgan stop/start ni tiklash."""
        if open_calls is None:  # eski server - ma'lumot yo'q
            return
        ids = {c["call_id"] for c in open_calls}
        if self.recorder.active and self.recorder.call_id not in ids:
            log.warning("call=%s serverda allaqachon tugagan (stop uzilishda yo'qolgan) - yozuv yopiladi",
                        self.recorder.call_id)
            self._finish_current()
        if not self.recorder.active and open_calls:
            newest = open_calls[0]
            cid = newest["call_id"]
            already = cid in self.seen or (QUEUE / f"{cid}.mp3").exists() \
                or (TMP / f"{cid}_mic.wav").exists() or (TMP / f"{cid}_spk.wav").exists()
            if newest["age_sec"] <= LATE_START_SEC and not already:
                log.warning("call=%s davom etmoqda (start uzilishda yo'qolgan, %s s oldin) - kech boshlanadi",
                            cid, newest["age_sec"])
                self._start_recording(cid)

    def _watchdog_loop(self):
        while True:
            time.sleep(10)
            with self.lock:
                if self.recorder.active and time.time() - self.recorder.started > MAX_CALL_SEC:
                    log.warning("call=%s %s s dan oshdi - stop kelmadi, yozuv majburan yopiladi",
                                self.recorder.call_id, MAX_CALL_SEC)
                    self._finish_current()
                    self.on_change()

    # --- WebSocket ---
    async def ws_loop(self):
        import websockets
        url = self.cfg["server"].replace("https://", "wss://", 1) + "/ws"
        headers = {"Authorization": f"Bearer {self.cfg['token']}"}
        while True:
            try:
                async with websockets.connect(url, ssl=ssl_ctx(), additional_headers=headers,
                                              ping_interval=20, ping_timeout=20, open_timeout=10) as ws:
                    self.connected = True; self.on_change()
                    log.info("serverga ulandi")
                    async for raw in ws:
                        try:
                            self.handle(json.loads(raw))
                        except Exception:
                            log.exception("buyruqni bajarishda xato: %s", raw)
            except Exception as e:
                log.warning("WS uzildi: %s", e)
            finally:
                if self.connected:
                    self.connected = False; self.on_change()
            await asyncio.sleep(RECONNECT_SEC)

    async def heartbeat_loop(self):
        import requests
        while True:
            try:
                await asyncio.to_thread(requests.post, self.cfg["server"] + "/api/heartbeat", timeout=10,
                                        verify=str(CERT), headers={"Authorization": f"Bearer {self.cfg['token']}"})
            except Exception as e:
                log.warning("heartbeat xato: %s", e)
            await asyncio.sleep(HEARTBEAT_SEC)

    async def main(self):
        await asyncio.gather(self.ws_loop(), self.heartbeat_loop())

    def start_background(self):
        # Avvalgi ishdan qolgan WAV larni ham MP3 ga o'giramiz (masalan, kompyuter o'chib qolgan bo'lsa)
        leftovers = sorted({p.name[:-8] for p in TMP.glob("*_???.wav")} if TMP.is_dir() else set())
        for cid in leftovers:
            files = {}
            for k in ("mic", "spk"):
                p = TMP / f"{cid}_{k}.wav"
                if p.is_file() and p.stat().st_size > MIN_WAV_BYTES:
                    files[k] = p
                else:
                    p.unlink(missing_ok=True)
            self.seen.add(cid)
            if files:
                log.info("avvalgi ishdan qolgan yozuv tiklanmoqda: %s", cid)
                self.jobs.put((cid, files))
        threading.Thread(target=self._postprocess_loop, name="mp3", daemon=True).start()
        threading.Thread(target=self._watchdog_loop, name="watchdog", daemon=True).start()
        self.uploader.start()
        threading.Thread(target=lambda: asyncio.run(self.main()), name="net", daemon=True).start()


# ======================= tizim paneli =======================

def make_icon(color):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((6, 6, 58, 58), fill=color)
    d.ellipse((24, 24, 40, 40), fill=(255, 255, 255, 255))
    return img


def run_tray(client: Client):
    import pystray
    colors = {"rec": (220, 40, 40, 255), "on": (40, 160, 70, 255), "off": (150, 150, 150, 255)}

    def state():
        return "rec" if client.recorder.active else ("on" if client.connected else "off")

    def title():
        s = {"rec": "Yozilmoqda", "on": "Serverga ulangan", "off": "Server bilan aloqa yo'q"}[state()]
        n = len(client.uploader.pending())
        return f"CallRec {VERSION} - {client.cfg['full_name']}: {s}" + (f" (navbatda {n})" if n else "")

    menu = pystray.Menu(
        pystray.MenuItem(lambda _i: title(), None, enabled=False),
        pystray.MenuItem("Jurnalni ochish", lambda: os.startfile(LOGDIR)),
    )  # "Chiqish" yo'q: operator dasturni o'chira olmaydi
    icon = pystray.Icon("CallRec", make_icon(colors[state()]), title(), menu)

    def refresh():
        try:
            icon.icon = make_icon(colors[state()])
            icon.title = title()[:120]
        except Exception:
            pass

    client.on_change = refresh
    icon.run()


# ======================= ishga tushirish =======================

def single_instance():
    h = ctypes.windll.kernel32.CreateMutexW(None, False, "Global\\CallRecClientMutex")
    if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        sys.exit(0)
    return h


def selftest(seconds: int):
    out_dir = DATA / "selftest"; out_dir.mkdir(parents=True, exist_ok=True)
    rec = Recorder()
    cid = "selftest_" + datetime.now().strftime("%H%M%S")
    rec.start(cid)
    time.sleep(seconds)
    _, files = rec.stop()
    out = out_dir / f"{cid}.mp3"
    make_mp3(files, out)
    for p in files.values():
        p.unlink(missing_ok=True)
    log.info("selftest OK: %s manbalar=%s", out, sorted(files))  # exe'da konsol yo'q - print emas


def main():
    warnings.filterwarnings("ignore", message=".*data discontinuity.*")
    p = argparse.ArgumentParser()
    p.add_argument("--register", action="store_true")
    p.add_argument("--selftest", type=int, metavar="SONIYA")
    p.add_argument("--console", action="store_true", help="jurnalni konsolga ham chiqarish")
    a = p.parse_args()
    setup_logging(console=a.console or a.selftest is not None)
    log.info("CallRec client %s ishga tushdi", VERSION)

    if a.selftest:
        selftest(a.selftest); return
    if a.register:
        registration_window(); return
    # avval yagona nusxa: avtoishga tushirish har 5 daqiqada takrorlanadi - ikkinchi oyna ochilmasin
    _mutex = single_instance()
    if not CONFIG.is_file() and not registration_window():
        return
    cfg = load_config()
    client = Client(cfg)
    client.start_background()
    run_tray(client)


if __name__ == "__main__":
    main()
