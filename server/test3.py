"""3-bosqich sinovi: HTTPS (nginx) orqali to'liq yo'l. Ishga tushirish (serverda):
sudo /opt/callrec/venv/bin/python test3.py
Oxirida sinov ma'lumotlari (operatorlar, qo'ng'iroqlar, papkalar) o'chiriladi.
"""
import asyncio, hashlib, json, os, shutil, ssl, subprocess, sys, tempfile, uuid
import urllib.request, urllib.error
from pathlib import Path

import websockets

BASE_URL = "https://127.0.0.1"
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
ADMIN = dict(l.strip().split("=", 1) for l in open("/opt/callrec/.env") if "=" in l)["ADMIN_KEY"]
REC = Path("/data/recordings")
results = []


def check(name, cond, extra=""):
    results.append(cond)
    print(("  OK  " if cond else "  XATO") + f"  {name} {extra}")


def req(method, path, body=None, headers=None, raw=False):
    h = dict(headers or {})
    data = None
    if isinstance(body, dict):
        data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
    elif isinstance(body, bytes):
        data = body
    r = urllib.request.Request(BASE_URL + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, context=CTX, timeout=20) as resp:
            b = resp.read()
            return resp.status, (b if raw else json.loads(b or b"null"))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def multipart(path, filename, content, token):
    bnd = uuid.uuid4().hex
    body = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
            f"Content-Type: audio/mpeg\r\n\r\n").encode() + content + f"\r\n--{bnd}--\r\n".encode()
    return req("POST", path, body, {"Content-Type": f"multipart/form-data; boundary={bnd}",
                                    "Authorization": f"Bearer {token}"})


async def main():
    tag = uuid.uuid4().hex[:6]
    ext1, ext2 = f"91{tag[:3]}", f"92{tag[:3]}"
    name = f"Sinov Operator {tag}"
    created_ops = []

    print("1) Ro'yxatdan o'tish va papka")
    s, r = req("POST", "/api/register", {"full_name": name, "ext": ext1, "computer_name": "TEST-PC", "admin_key": ADMIN})
    check("register 200", s == 200, str(r)[:120])
    created_ops.append(r["operator_id"]); tok1, folder1 = r["token"], r["folder"]
    check("papka ochildi", (REC / folder1).is_dir(), folder1)
    s, r = req("POST", "/api/register", {"full_name": name, "ext": ext2, "computer_name": "TEST-PC2", "admin_key": ADMIN})
    created_ops.append(r["operator_id"])
    check("bir xil ism -> _2", r["folder"] == folder1 + "_2", r["folder"])
    s, r = req("POST", "/api/register", {"full_name": "X", "ext": "1", "computer_name": "", "admin_key": "notogri"})
    check("noto'g'ri admin kaliti -> 403", s in (403, 422), str(s))
    s, r = req("POST", "/api/register", {"full_name": "Boshqa", "ext": ext1, "computer_name": "", "admin_key": ADMIN})
    check("takror ichki raqam -> 409", s == 409, str(s))

    print("2) WebSocket, start/stop, yuklash")
    async with websockets.connect("wss://127.0.0.1/ws", ssl=CTX,
                                  additional_headers={"Authorization": f"Bearer {tok1}"}) as ws:
        hello = json.loads(await asyncio.wait_for(ws.recv(), 5))
        check("WS hello", hello.get("cmd") == "hello", str(hello))
        s, r = req("POST", "/api/calls/start", {"ext": ext1, "customer_number": "+998 90 123-45-67", "direction": "in"},
                   {"X-Admin-Key": ADMIN})
        check("start API", s == 200 and r["delivered"], str(r))
        call_id = r["call_id"]
        msg = json.loads(await asyncio.wait_for(ws.recv(), 5))
        check("WS start buyrug'i keldi", msg.get("cmd") == "start" and msg.get("call_id") == call_id, str(msg))
        await asyncio.sleep(2)
        s, r = req("POST", f"/api/calls/{call_id}/stop", None, {"X-Admin-Key": ADMIN})
        check("stop API", s == 200 and r["delivered"], str(r))
        msg = json.loads(await asyncio.wait_for(ws.recv(), 5))
        check("WS stop buyrug'i keldi", msg.get("cmd") == "stop", str(msg))

    with tempfile.TemporaryDirectory() as td:
        mp3 = Path(td) / "t.mp3"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=440:d=3", "-ac", "2",
                        "-codec:a", "libmp3lame", "-b:a", "64k", str(mp3)], check=True)
        content = mp3.read_bytes()
    sha = hashlib.sha256(content).hexdigest()

    s, r = multipart(f"/api/calls/{call_id}/upload", "t.mp3", content, "notogri-token")
    check("noto'g'ri token -> 401", s == 401, str(s))
    s, r = multipart(f"/api/calls/{call_id}/upload", "t.mp3", content, tok1)
    check("yuklash 200 va sha256 mos", s == 200 and r["sha256"] == sha, str(r)[:150])
    files = list((REC / folder1).rglob("*.mp3"))
    check("fayl to'g'ri papkada", len(files) == 1, str(files))
    if files:
        f = files[0]
        check("fayl nomi: sana_vaqt_raqam.mp3", f.name.endswith("_+998901234567.mp3") and f.parent.name.count("-") == 2,
              str(f.relative_to(REC)))
    s, r = multipart(f"/api/calls/{call_id}/upload", "t.mp3", content, tok1)
    check("qayta yuborish -> duplicate OK", s == 200 and r.get("duplicate"), str(r)[:100])

    print("3) Qidirish va tinglash")
    s, r = req("GET", "/api/calls?number=998901234567", None, {"X-Admin-Key": ADMIN})
    found = [c for c in r if c["id"] == call_id] if s == 200 else []
    check("raqam bo'yicha topildi", len(found) == 1 and found[0]["status"] == "saved", str(found)[:150])
    s, b = req("GET", f"/api/calls/{call_id}/audio", None, {"X-Admin-Key": ADMIN}, raw=True)
    check("audio yuklab olindi, bir xil", s == 200 and hashlib.sha256(b).hexdigest() == sha)
    s, _ = req("GET", f"/api/calls/{call_id}/audio", None, {"X-Admin-Key": "notogri"})
    check("ruxsatsiz -> 403", s == 403, str(s))
    s, r = req("POST", "/api/heartbeat", None, {"Authorization": f"Bearer {tok1}"})
    check("heartbeat", s == 200, str(r))

    # tozalash
    ids = ",".join(str(i) for i in created_ops)
    subprocess.run(["sudo", "-u", "postgres", "psql", "-d", "callrec", "-qc",
                    f"DELETE FROM audit_log WHERE call_id IN (SELECT id FROM calls WHERE operator_id IN ({ids}));"
                    f"DELETE FROM calls WHERE operator_id IN ({ids}); DELETE FROM operators WHERE id IN ({ids});"],
                   check=True)
    shutil.rmtree(REC / folder1, ignore_errors=True)
    shutil.rmtree(REC / (folder1 + "_2"), ignore_errors=True)
    print("Sinov ma'lumotlari o'chirildi.")
    print(f"NATIJA: {sum(results)}/{len(results)} OK")
    sys.exit(0 if all(results) else 1)


asyncio.run(main())
