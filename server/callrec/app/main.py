"""CallRec server API (3-bosqich).

Operator: ro'yxatdan o'tish, WebSocket, heartbeat, yozuvni yuklash.
Admin (X-Admin-Key sarlavhasi): qo'ng'iroqni boshlash/tugatish (ATS ulanguncha sinov uchun),
qidirish va tinglash. Veb-panel login/rollari 7-bosqichda qo'shiladi.
"""
import hashlib
import logging
import os
import re
import secrets
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional
from uuid import UUID

from fastapi import (Depends, FastAPI, File, Header, HTTPException, Query, UploadFile,
                     WebSocket, WebSocketDisconnect)
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import ami, db
from .ws import manager

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("callrec")

ADMIN_KEY = os.environ["ADMIN_KEY"]
BASE = Path(os.environ.get("RECORDINGS_DIR", "/data/recordings")).resolve()
MAX_UPLOAD = int(os.environ.get("MAX_UPLOAD_MB", "200")) * 1024 * 1024

app = FastAPI(title="CallRec server", version="0.4.0")


# ---------------- yordamchi ----------------

def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def safe_name(name: str) -> str:
    name = unicodedata.normalize("NFKC", name).strip()
    name = re.sub(r"[^\w\-]+", "_", name).strip("_")
    return name[:80] or "operator"


def unique_folder(base_name: str) -> str:
    folder, n = base_name, 2
    while (BASE / folder).exists() or db.folder_exists(folder):
        folder = f"{base_name}_{n}"
        n += 1
    return folder


def clean_number(number: str) -> str:
    return re.sub(r"[^0-9+]", "", number or "")[:32] or "unknown"


def require_admin(x_admin_key: str = Header(..., alias="X-Admin-Key")):
    if not secrets.compare_digest(x_admin_key, ADMIN_KEY):
        raise HTTPException(403, "Admin kaliti noto'g'ri")
    return "admin"


def _operator_from_auth(authorization: Optional[str]):
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization[7:].strip()
    if not token:
        return None
    return db.operator_by_token_hash(sha256_text(token))


def current_operator(authorization: Optional[str] = Header(None)):
    op = _operator_from_auth(authorization)
    if not op:
        raise HTTPException(401, "Token noto'g'ri yoki operator faol emas")
    return op


# ---------------- umumiy ----------------

@app.get("/api/health")
def health():
    return {"ok": True, "time": datetime.now().isoformat(timespec="seconds"),
            "online_operators": len(manager.online()),
            "ami": {k: ami.status[k] for k in ("enabled", "connected", "since")}}


@app.get("/api/ami")
def ami_status(_=Depends(require_admin)):
    return ami.status


# ---------------- ro'yxatdan o'tish ----------------

class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    ext: str = Field(min_length=1, max_length=20)
    computer_name: str = Field(default="", max_length=120)
    admin_key: str


@app.post("/api/register")
def register(d: RegisterIn):
    if not secrets.compare_digest(d.admin_key, ADMIN_KEY):
        raise HTTPException(403, "Admin kaliti noto'g'ri")
    ext = d.ext.strip()
    if db.ext_exists(ext):
        raise HTTPException(409, f"{ext} ichki raqami allaqachon ro'yxatda")
    folder = unique_folder(safe_name(d.full_name))
    (BASE / folder).mkdir(parents=True, exist_ok=True)  # <- papka avtomatik ochiladi
    token = secrets.token_urlsafe(32)
    op_id = db.insert_operator(d.full_name.strip(), folder, ext, sha256_text(token), d.computer_name.strip())
    log.info("ro'yxatdan o'tdi: id=%s folder=%s ext=%s pc=%s", op_id, folder, ext, d.computer_name)
    return {"operator_id": op_id, "folder": folder, "token": token}


# ---------------- operator: WebSocket va heartbeat ----------------

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    op = await run_in_threadpool(_operator_from_auth, ws.headers.get("authorization"))
    if not op:
        await ws.close(code=4401, reason="unauthorized")
        return
    await ws.accept()
    await manager.connect(op["id"], ws)
    await run_in_threadpool(db.touch_operator, op["id"])
    try:
        # Ochiq qo'ng'iroqlar: client uzilib qolgan paytda yo'qolgan start/stop ni tiklash uchun (6-bosqich)
        rows = await run_in_threadpool(db.open_calls, op["id"])
        open_calls = [{"call_id": str(r["id"]), "customer_number": r["customer_number"],
                       "direction": r["direction"], "age_sec": r["age_sec"]} for r in rows]
        await ws.send_json({"cmd": "hello", "operator_id": op["id"], "folder": op["folder_name"],
                            "open_calls": open_calls})
        while True:
            await ws.receive_text()  # client ping/ack; faqat "tirik" belgisi
            await run_in_threadpool(db.touch_operator, op["id"])
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(op["id"], ws)


@app.post("/api/heartbeat")
def heartbeat(op=Depends(current_operator)):
    db.touch_operator(op["id"])
    return {"ok": True, "server_time": datetime.now().isoformat(timespec="seconds")}


# ---------------- qo'ng'iroq boshlanishi / tugashi ----------------
# 4-bosqichda ami.py aynan start_call / stop_call funksiyalarini chaqiradi.

async def start_call(ext: str, number: str, direction: str):
    op = await run_in_threadpool(db.operator_by_ext, ext)
    if not op:
        return None, False
    row = await run_in_threadpool(db.create_call, op["id"], clean_number(number), direction, datetime.now())
    delivered = await manager.send(op["id"], {
        "cmd": "start", "call_id": str(row["id"]), "customer_number": clean_number(number),
        "direction": direction, "started_at": row["started_at"].isoformat(timespec="seconds")})
    log.info("start: call=%s ext=%s number=%s delivered=%s", row["id"], ext, number, delivered)
    return row["id"], delivered


async def stop_call(call_id):
    row = await run_in_threadpool(db.end_call, call_id, datetime.now())
    if not row:
        return None, False
    delivered = await manager.send(row["operator_id"], {"cmd": "stop", "call_id": str(call_id)})
    log.info("stop: call=%s duration=%s delivered=%s", call_id, row["duration_sec"], delivered)
    return row, delivered


async def _is_operator_ext(ext: str) -> bool:
    return await run_in_threadpool(db.operator_by_ext, ext) is not None


_ami_task = None


@app.on_event("startup")
async def _start_ami():
    global _ami_task
    import asyncio
    _ami_task = asyncio.create_task(ami.run(start_call, stop_call, _is_operator_ext))


@app.on_event("shutdown")
async def _stop_ami():
    if _ami_task:
        _ami_task.cancel()


class StartIn(BaseModel):
    ext: str
    customer_number: str
    direction: str = Field(pattern="^(in|out)$")


@app.post("/api/calls/start")
async def api_start(d: StartIn, _=Depends(require_admin)):
    call_id, delivered = await start_call(d.ext, d.customer_number, d.direction)
    if call_id is None:
        raise HTTPException(404, f"{d.ext} ichki raqamli faol operator yo'q")
    return {"call_id": str(call_id), "delivered": delivered}


@app.post("/api/calls/{call_id}/stop")
async def api_stop(call_id: UUID, _=Depends(require_admin)):
    row, delivered = await stop_call(call_id)
    if row is None:
        raise HTTPException(404, "Qo'ng'iroq topilmadi yoki allaqachon tugagan")
    return {"call_id": str(call_id), "duration_sec": row["duration_sec"], "delivered": delivered}


# ---------------- yozuvni yuklash ----------------

@app.post("/api/calls/{call_id}/upload")
async def upload(call_id: UUID, file: UploadFile = File(...), op=Depends(current_operator)):
    call = await run_in_threadpool(db.get_call, call_id, op["id"])
    if not call:
        raise HTTPException(404, "Qo'ng'iroq topilmadi")

    number = clean_number(call["customer_number"])
    day = call["started_at"].strftime("%Y-%m-%d")
    folder = BASE / op["folder_name"] / day
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / f".{call_id}.part"

    sha, size = hashlib.sha256(), 0
    try:
        with open(tmp, "wb") as f:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD:
                    raise HTTPException(413, "Fayl juda katta")
                f.write(chunk)
                sha.update(chunk)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    digest = sha.hexdigest()

    # Qayta yuborish (client javobni olmay qolgan bo'lsa): bir xil fayl bo'lsa - OK
    if call["status"] == "saved" and call["file_path"]:
        tmp.unlink(missing_ok=True)
        if call["sha256"] == digest:
            return {"ok": True, "sha256": digest, "size": call["file_size"], "duplicate": True}
        raise HTTPException(409, "Bu qo'ng'iroq uchun boshqa fayl allaqachon saqlangan")
    if size == 0:
        tmp.unlink(missing_ok=True)
        raise HTTPException(400, "Bo'sh fayl")

    stem = f"{call['started_at']:%Y-%m-%d_%H-%M-%S}_{number}"
    dest, n = folder / f"{stem}.mp3", 2
    while dest.exists():
        dest = folder / f"{stem}_{n}.mp3"
        n += 1
    tmp.rename(dest)  # fayl faqat to'liq yuklangach paydo bo'ladi
    await run_in_threadpool(db.finish_call, call_id, str(dest), size, digest)
    log.info("saqlandi: call=%s %s (%s bayt)", call_id, dest, size)
    return {"ok": True, "sha256": digest, "size": size, "file": dest.name}


# ---------------- qidirish va tinglash (admin) ----------------

@app.get("/api/calls")
def calls(date_from: Optional[date] = None, date_to: Optional[date] = None,
          operator_id: Optional[int] = None, number: Optional[str] = None,
          limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0),
          _=Depends(require_admin)):
    to = date_to + timedelta(days=1) if date_to else None
    rows = db.search_calls(date_from, to, operator_id, re.sub(r"[^0-9+]", "", number or "") or None,
                           limit, offset)
    for r in rows:
        r["id"] = str(r["id"])
    return rows


@app.get("/api/operators")
def operators(_=Depends(require_admin)):
    online = manager.online()
    rows = db.list_operators()
    for r in rows:
        r["online"] = r["id"] in online
    return rows


@app.get("/api/calls/{call_id}/audio")
def audio(call_id: UUID, download: bool = False, user=Depends(require_admin)):
    call = db.get_call_any(call_id)
    if not call or not call["file_path"]:
        raise HTTPException(404, "Yozuv topilmadi")
    path = Path(call["file_path"]).resolve()
    if BASE not in path.parents or not path.is_file():
        raise HTTPException(404, "Fayl diskda yo'q")
    db.audit(user, "download" if download else "listen", call_id)
    return FileResponse(path, media_type="audio/mpeg",
                        filename=path.name if download else None)
