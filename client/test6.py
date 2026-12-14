"""6-bosqich: Client chidamliligi sinovlari (haqiqiy client + haqiqiy server).

Ishga tushirish (CallRec papkasidan):
    E:\\CallRec-dev\\venv\\Scripts\\python.exe client\\test6.py [ssenariy ...]
Ssenariylar: normal, ws_drop, late_start, upload_retry, client_kill, big_upload, long_call (sukut: hammasi)

Sinov operatori "Sinov 6" (ext 9906) yaratiladi va oxirida serverdan ham, bu kompyuterdan ham o'chiriladi.
Diqqat: C:\\ProgramData\\CallRec\\config.json sinov vaqtida almashtiriladi (oldingisi saqlab qo'yiladi va qaytariladi).
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import callrec_client as cc  # noqa: E402

SERVER = "https://192.168.0.250"          # operatorlar ulanadigan LAN manzil
ADMIN_HOST = "server_admin@192.168.56.10"  # boshqaruv (host-only) kanali
SSH = ["ssh", "-i", str(Path.home() / ".ssh" / "callrec_server"), "-o", "BatchMode=yes", ADMIN_HOST]
EXT = "9906"
PY = sys.executable
LOG = cc.LOGDIR / "client.log"
results = []


def ssh(cmd, check=True):
    r = subprocess.run(SSH + [cmd], capture_output=True, text=True, timeout=120)
    if check and r.returncode != 0:
        raise RuntimeError(f"ssh xato: {cmd}\n{r.stderr}")
    return r.stdout.strip()


def adm(*args):
    q = " ".join("'" + a.replace("'", "'\\''") + "'" for a in args)
    return ssh(f"bash /tmp/adm.sh {q}")


def log_pos():
    return LOG.stat().st_size if LOG.exists() else 0


def log_since(pos):
    with open(LOG, "rb") as f:
        f.seek(pos)
        return f.read().decode("utf-8", "replace")


def wait_log(pos, text, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if text in log_since(pos):
            return True
        time.sleep(1)
    return False


def call_state(cid):
    s = adm("call", cid).split("|")
    return {"status": s[0], "duration": int(s[1]), "size": int(s[2]), "path": s[3]} if len(s) == 4 else {}


def check(name, ok, info=""):
    results.append((name, ok, info))
    print(("  OK   " if ok else "  XATO ") + name + (f" — {info}" if info else ""), flush=True)


class ClientProc:
    def __init__(self):
        self.p = None

    def start(self, wait=True):
        pos = log_pos()
        # CALLREC_TEST_EXE=...\CallRec.exe berilsa yig'ilgan exe sinaladi (9-bosqich), aks holda python skript
        exe = os.environ.get("CALLREC_TEST_EXE")
        cmd = [exe] if exe else [PY, str(HERE / "callrec_client.py")]
        self.p = subprocess.Popen(cmd, creationflags=cc.NO_WINDOW)
        if wait and not wait_log(pos, "serverga ulandi", 30):
            raise RuntimeError("client serverga ulanmadi")

    def kill(self):
        if self.p and self.p.poll() is None:
            self.p.kill(); self.p.wait()


client = ClientProc()


def start_call(number="+998900000006"):
    d = json.loads(adm("start", EXT, number, "in"))
    return d["call_id"], d["delivered"]


# ---------------- ssenariylar ----------------

def sc_normal():
    print("[normal] oddiy qo'ng'iroq 5 s")
    pos = log_pos()
    cid, dlv = start_call()
    check("start yetkazildi", dlv)
    time.sleep(5)
    adm("stop", cid)
    ok = wait_log(pos, f"yuklandi: {cid}", 60)
    st = call_state(cid)
    check("yozuv serverga saqlandi", ok and st.get("status") == "saved", str(st))


def sc_ws_drop():
    print("[ws_drop] qo'ng'iroq paytida server qayta ishga tushadi, stop aloqa yo'qligida beriladi")
    pos = log_pos()
    cid, _ = start_call()
    time.sleep(3)
    # callrec qayta ishga tushadi -> WS uziladi; client 5 s dan keyin qayta ulanadi. Stop shu oraliqda.
    ssh("sudo systemctl restart callrec; for i in $(seq 20); do curl -s -o /dev/null http://127.0.0.1:8000/api/health && break; sleep 0.3; done")
    r = json.loads(adm("stop", cid))
    check("stop paytida client uzilgan edi", r.get("delivered") is False, f"delivered={r.get('delivered')}")
    ok = wait_log(pos, f"yuklandi: {cid}", 60)
    st = call_state(cid)
    check("qayta ulangach yozuv to'xtadi va saqlandi", ok and st.get("status") == "saved", str(st))


def sc_late_start():
    print("[late_start] start client o'chiq paytida keladi -> client yoqilganda kech bo'lsa ham yozadi")
    client.kill()
    cid, dlv = start_call()
    check("start paytida client o'chiq edi", dlv is False, f"delivered={dlv}")
    pos = log_pos()
    client.start()
    check("client qo'ng'iroqni kech boshladi", wait_log(pos, f"call={cid} davom etmoqda", 15))
    time.sleep(4)
    adm("stop", cid)
    ok = wait_log(pos, f"yuklandi: {cid}", 60)
    st = call_state(cid)
    check("kech boshlangan yozuv saqlandi", ok and st.get("status") == "saved", str(st))


def sc_upload_retry():
    print("[upload_retry] yozuv paytida server (nginx) o'chadi -> MP3 navbatda kutadi -> server qaytgach yuklanadi")
    pos = log_pos()
    cid, _ = start_call()
    time.sleep(4)
    ssh("sudo nginx -s stop")
    try:
        adm("stop", cid)          # uvicorn orqali; client uzilgan, stop yetmaydi
        client.kill()             # yozuv WAV holida diskda qoladi
        client.start(wait=False)  # server yo'q: WAV -> MP3 -> yuklash xatosi
        failed = wait_log(pos, f"yuklab bo'lmadi {cid}", 30)
        check("server yo'qligida yuklash xatosi, qayta urinish rejalashtirildi", failed)
        check("MP3 navbatda saqlanib turibdi", (cc.QUEUE / f"{cid}.mp3").is_file())
        client.kill()             # client o'chsa ham navbat yo'qolmasligi kerak
        check("client o'chgandan keyin ham MP3 navbatda", (cc.QUEUE / f"{cid}.mp3").is_file())
        pos2 = log_pos()
        client.start(wait=False)
        check("qayta ishga tushgan client navbatdagi faylni yana urindi", wait_log(pos2, f"yuklab bo'lmadi {cid}", 30))
    finally:
        ssh("sudo systemctl start nginx")
    t0 = time.time()
    ok = wait_log(pos2, f"yuklandi: {cid}", 100)  # 1-qayta urinish 60 s dan keyin
    st = call_state(cid)
    check("server qaytgach 1 daqiqalik qayta urinishda yuklandi", ok and st.get("status") == "saved",
          f"{time.time() - t0:.0f} s kutildi, {st}")
    check("navbat bo'shadi", not (cc.QUEUE / f"{cid}.mp3").exists())


def sc_client_kill():
    print("[client_kill] yozuv paytida client o'ldiriladi -> qayta ishga tushganda tiklanadi")
    pos = log_pos()
    cid, _ = start_call()
    time.sleep(6)
    client.kill()
    adm("stop", cid)
    wavs = list(cc.TMP.glob(f"{cid}_*.wav"))
    check("WAV fayllar diskda qoldi", len(wavs) >= 1, ", ".join(p.name for p in wavs))
    client.start()
    ok = wait_log(pos, f"yuklandi: {cid}", 60)
    st = call_state(cid)
    check("tiklangan yozuv yuklandi", ok and st.get("status") == "saved", str(st))
    mp3 = st.get("path", "")
    if mp3:
        dur = ssh(f"sudo ffprobe -v error -show_entries format=duration -of csv=p=0 '{mp3}'")
        check("tiklangan yozuv uzunligi to'liq (~6 s)", float(dur) >= 5.0, f"{float(dur):.1f} s")


def sc_big_upload():
    print("[big_upload] 60 daqiqalik yozuv (taxminan 29 MB) yuklanishi")
    cfg = cc.load_config()
    client.kill()  # client bu qo'ng'iroqni o'zi yozib yuklamasligi uchun (aks holda server 409 qaytaradi)
    cid, _ = start_call()
    adm("stop", cid)
    big = cc.TMP / "big60.mp3"
    subprocess.run([cc.find_ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-t", "3600", "-i",
                    "anoisesrc=r=16000:a=0.05", "-ac", "2", "-b:a", "64k", "-f", "mp3", str(big)], check=True)
    import requests, hashlib
    data = big.read_bytes()
    t0 = time.time()
    r = requests.post(f"{SERVER}/api/calls/{cid}/upload", timeout=120, verify=str(cc.CERT),
                      headers={"Authorization": f"Bearer {cfg['token']}"}, files={"file": ("x.mp3", data, "audio/mpeg")})
    dt = time.time() - t0
    big.unlink(missing_ok=True)
    ok = r.status_code == 200 and r.json().get("sha256") == hashlib.sha256(data).hexdigest()
    check("60 daqiqalik yozuv yuklandi", ok, f"{len(data)/1e6:.1f} MB, {dt:.1f} s, HTTP {r.status_code}")
    client.start()


def sc_long_call():
    print("[long_call] stop umuman kelmasa — maksimal uzunlik himoyasi (CALLREC_MAX_CALL_SEC=20)")
    client.kill()
    os.environ["CALLREC_MAX_CALL_SEC"] = "20"
    try:
        client.start()
        pos = log_pos()
        cid, _ = start_call()
        ok = wait_log(pos, f"yuklandi: {cid}", 90)
        check("stop'siz yozuv chegarada to'xtadi va yuklandi", ok, "")
    finally:
        os.environ.pop("CALLREC_MAX_CALL_SEC", None)
        client.kill(); client.start()


def sc_short_call():
    print("[short_call] juda qisqa qo'ng'iroq (darhol stop) - bo'sh fayl qolmasligi kerak")
    pos = log_pos()
    cid, _ = start_call()
    adm("stop", cid)
    time.sleep(3)
    left = list(cc.TMP.glob(f"{cid}_*")) + list(cc.QUEUE.rglob(f"{cid}*"))
    check("qisqa qo'ng'iroqdan qoldiq yo'q", not left, ", ".join(p.name for p in left))
    client.kill()
    pos = log_pos()
    client.start()
    time.sleep(5)
    check("qayta ishga tushganda qisqa qo'ng'iroq 'tiklanmadi'", f"MP3 tayyor: {cid}" not in log_since(pos))


ALL = {"normal": sc_normal, "short_call": sc_short_call, "ws_drop": sc_ws_drop, "late_start": sc_late_start, "upload_retry": sc_upload_retry,
       "client_kill": sc_client_kill, "big_upload": sc_big_upload, "long_call": sc_long_call}


def main():
    names = sys.argv[1:] or list(ALL)
    backup = cc.CONFIG.with_suffix(".bak-test6")
    if cc.CONFIG.exists():
        shutil.copy2(cc.CONFIG, backup)
    subprocess.run(["scp", "-q", "-i", SSH[2], str(HERE.parent / "server" / "adm.sh"), f"{ADMIN_HOST}:/tmp/adm.sh"], check=True)
    ssh("sed -i 's/\\r$//' /tmp/adm.sh")
    adm("purge", EXT)
    seen_bak = cc.SEEN.with_suffix(".bak-test6")
    if cc.SEEN.exists():
        cc.SEEN.replace(seen_bak)
    for d in (cc.TMP, cc.QUEUE):  # oldingi sinovlardan qolgan fayllar
        shutil.rmtree(d, ignore_errors=True)
    try:
        reg = json.loads(adm("register", "Sinov 6", EXT, os.environ.get("COMPUTERNAME", "pc")))
        cc.fetch_server_cert(SERVER)
        cc.save_config(SERVER, reg["operator_id"], reg["folder"], "Sinov 6", EXT, reg["token"])
        del reg
        client.start()
        for n in names:
            try:
                ALL[n]()
            except Exception as e:
                check(f"{n}: kutilmagan xato", False, str(e))
        time.sleep(15)  # oxirgi yuklash/qayta urinishlar tugashi uchun
        left = [str(p.relative_to(cc.DATA)) for d in (cc.TMP, cc.QUEUE) if d.is_dir() for p in d.rglob("*") if p.is_file()]
        check("client papkasida qoldiq fayl yo'q (tmp, queue, rejected)", not left, ", ".join(left))
    finally:
        client.kill()
        cc.SEEN.unlink(missing_ok=True)
        if seen_bak.exists():
            seen_bak.replace(cc.SEEN)
        print("tozalash:", adm("purge", EXT))
        cc.CONFIG.unlink(missing_ok=True)
        if backup.exists():
            backup.replace(cc.CONFIG)
        ssh("rm -f /tmp/adm.sh", check=False)
    bad = [r for r in results if not r[1]]
    print(f"\nNATIJA: {len(results) - len(bad)}/{len(results)} o'tdi")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
