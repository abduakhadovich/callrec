"""4-bosqich: Asterisk AMI orqali qo'ng'iroq boshlanishi/tugashini aniqlash.

Sozlama (/opt/callrec/.env). AMI_HOST bo'lmasa modul o'chiq:
    AMI_HOST=192.168.0.x      AMI_PORT=5038
    AMI_USER=callrec          AMI_SECRET=...   (tools\\set-ami.ps1 yashirin kiritadi)
    AMI_EXT_RE=^(?:PJSIP|SIP|IAX2)/(\\d{2,6})-   (kanal nomidan ichki raqamni ajratish)

Mantiq (Asterisk 12+ "bridge" hodisalari):
  * BridgeEnter: ko'prikda 2 kanal bo'lsa va ulardan biri operator kanali bo'lsa (ichki raqami ro'yxatda)
    -> start_call(ext, mijoz raqami, yo'nalish). Suhbat javob berilgandan keyin boshlanadi (qo'ng'iroq
    jiringlayotganda yozilmaydi).
  * Operator kanali ko'prikdan chiqsa (BridgeLeave) yoki uzilsa (Hangup) -> stop_call(call_id).
  * Yo'nalish: operator kanali qo'ng'iroqni boshlagan bo'lsa (Uniqueid == Linkedid) -> "out", aks holda "in".
  * Mijoz raqami: "in" -> qarshi kanalning CallerIDNum; "out" -> operator kanalining ConnectedLineNum
    (bo'lmasa qarshi kanalning Exten / CallerIDNum).
  * Ikki operator o'zaro gaplashsa - ikkalasi ham yoziladi.
  * Ulanish uzilsa 5..60 s oraliqda qayta ulanadi; uzilish paytida ochiq qolgan qo'ng'iroqlar yopiladi
    (aks holda stop hech qachon kelmaydi).
Haqiqiy ATS'da sinab ko'rilmagan: kanal nomlari / CallerID maydonlari dialplan'ga qarab farq qilishi mumkin.
"""
import asyncio
import logging
import os
import re
import time

log = logging.getLogger("callrec.ami")

HOST = os.environ.get("AMI_HOST", "").strip()
PORT = int(os.environ.get("AMI_PORT", "5038"))
USER = os.environ.get("AMI_USER", "")
SECRET = os.environ.get("AMI_SECRET", "")
EXT_RE = re.compile(os.environ.get("AMI_EXT_RE", r"^(?:PJSIP|SIP|IAX2)/(\d{2,6})-"))
EVENTS = {"BridgeEnter", "BridgeLeave", "Hangup", "FullyBooted"}

status = {"enabled": bool(HOST), "connected": False, "since": None, "last_error": None,
          "events": 0, "calls_started": 0}


def ext_of(channel: str):
    m = EXT_RE.match(channel or "")
    return m.group(1) if m else None


def clean(v):
    v = (v or "").strip()
    return "" if v in ("<unknown>", "unknown", "s") else v


class Tracker:
    """AMI hodisalaridan qo'ng'iroqlarni hisoblaydi. Tarmoqdan mustaqil - sinovda to'g'ridan-to'g'ri chaqiriladi."""

    def __init__(self, start_call, stop_call, is_operator_ext):
        self.start_call, self.stop_call, self.is_op = start_call, stop_call, is_operator_ext
        self.bridges: dict[str, dict[str, dict]] = {}   # bridge -> {channel: hodisa}
        self.active: dict[str, object] = {}             # operator kanali -> call_id

    async def handle(self, ev: dict):
        name = ev.get("Event")
        ch = ev.get("Channel", "")
        if name == "BridgeEnter":
            members = self.bridges.setdefault(ev.get("BridgeUniqueid", ""), {})
            members[ch] = ev
            if len(members) == 2:
                for c, e in list(members.items()):
                    other = next(v for k, v in members.items() if k != c)
                    await self._maybe_start(c, e, other)
        elif name == "BridgeLeave":
            b = ev.get("BridgeUniqueid", "")
            self.bridges.get(b, {}).pop(ch, None)
            if not self.bridges.get(b):
                self.bridges.pop(b, None)
            await self._stop(ch, "ko'prikdan chiqdi")
        elif name == "Hangup":
            for m in self.bridges.values():
                m.pop(ch, None)
            await self._stop(ch, f"uzildi ({ev.get('Cause-txt', '')})")

    async def _maybe_start(self, ch, e, other):
        ext = ext_of(ch)
        if not ext or ch in self.active or not await self.is_op(ext):
            return
        direction = "out" if e.get("Uniqueid") and e.get("Uniqueid") == e.get("Linkedid") else "in"
        if direction == "in":
            number = clean(other.get("CallerIDNum")) or clean(e.get("ConnectedLineNum"))
        else:
            number = clean(e.get("ConnectedLineNum")) or clean(other.get("Exten")) or clean(other.get("CallerIDNum"))
        call_id, delivered = await self.start_call(ext, number or "unknown", direction)
        if call_id:
            self.active[ch] = call_id
            status["calls_started"] += 1
            log.info("AMI start: ext=%s %s %s call=%s delivered=%s", ext, direction, number, call_id, delivered)

    async def _stop(self, ch, why):
        call_id = self.active.pop(ch, None)
        if call_id:
            await self.stop_call(call_id)
            log.info("AMI stop: kanal=%s call=%s (%s)", ch, call_id, why)

    async def close_all(self, why):
        for ch in list(self.active):
            await self._stop(ch, why)
        self.bridges.clear()


async def _read_msg(reader) -> dict:
    msg = {}
    while True:
        line = await reader.readline()
        if not line:
            raise ConnectionError("AMI ulanishi yopildi")
        line = line.decode("utf-8", "replace").rstrip("\r\n")
        if not line:
            if msg:
                return msg
            continue
        k, sep, v = line.partition(":")
        if sep:
            msg[k.strip()] = v.strip()


async def run(start_call, stop_call, is_operator_ext):
    if not HOST:
        log.info("AMI o'chiq (AMI_HOST berilmagan)")
        return
    tracker = Tracker(start_call, stop_call, is_operator_ext)
    delay = 5
    while True:
        writer = None
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(HOST, PORT), 10)
            banner = (await reader.readline()).decode(errors="replace").strip()
            writer.write(f"Action: Login\r\nUsername: {USER}\r\nSecret: {SECRET}\r\nEvents: call\r\n"
                         f"ActionID: login\r\n\r\n".encode())
            await writer.drain()
            while True:
                r = await asyncio.wait_for(_read_msg(reader), 10)
                if r.get("ActionID") == "login":
                    break
            if r.get("Response") != "Success":
                raise PermissionError(f"AMI login rad etildi: {r.get('Message')}")
            status.update(connected=True, since=time.strftime("%Y-%m-%dT%H:%M:%S"), last_error=None)
            log.info("AMI ulandi: %s:%s (%s)", HOST, PORT, banner)
            delay = 5
            last = time.monotonic()
            while True:
                try:
                    ev = await asyncio.wait_for(_read_msg(reader), 30)
                except asyncio.TimeoutError:
                    # jimlik: ulanish tirikligini Ping bilan tekshiramiz
                    if time.monotonic() - last > 90:
                        raise ConnectionError("AMI 90 s javob bermadi")
                    writer.write(b"Action: Ping\r\nActionID: ping\r\n\r\n")
                    await writer.drain()
                    continue
                last = time.monotonic()
                if ev.get("Event") in EVENTS:
                    status["events"] += 1
                    try:
                        await tracker.handle(ev)
                    except Exception:
                        log.exception("AMI hodisasini qayta ishlashda xato: %s", ev)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            status.update(connected=False, last_error=str(e))
            log.warning("AMI: %s; %s s dan keyin qayta ulanadi", e, delay)
        finally:
            status["connected"] = False
            if writer:
                writer.close()
        # uzilish paytida Hangup kelmaydi - ochiq qo'ng'iroqlarni yopamiz
        await tracker.close_all("AMI ulanishi uzildi")
        await asyncio.sleep(delay)
        delay = min(delay * 2, 60)
