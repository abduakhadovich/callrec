"""Client dasturlarga WebSocket orqali buyruq yuborish (start/stop).

Diqqat: ulanishlar xotirada saqlanadi, shuning uchun uvicorn faqat 1 worker bilan ishlaydi.
"""
import asyncio
import logging

from fastapi import WebSocket

log = logging.getLogger("callrec.ws")


class Manager:
    def __init__(self):
        self._conns: dict[int, WebSocket] = {}
        self._lock = asyncio.Lock()

    async def connect(self, op_id: int, ws: WebSocket):
        async with self._lock:
            old = self._conns.get(op_id)
            self._conns[op_id] = ws
        if old is not None and old is not ws:
            try:
                await old.close(code=4000, reason="replaced")
            except Exception:
                pass
        log.info("operator %s ulandi", op_id)

    async def disconnect(self, op_id: int, ws: WebSocket):
        async with self._lock:
            if self._conns.get(op_id) is ws:
                del self._conns[op_id]
        log.info("operator %s uzildi", op_id)

    def online(self) -> set[int]:
        return set(self._conns)

    async def send(self, op_id: int, msg: dict) -> bool:
        ws = self._conns.get(op_id)
        if ws is None:
            log.warning("operator %s onlayn emas, buyruq yetkazilmadi: %s", op_id, msg)
            return False
        try:
            await ws.send_json(msg)
            return True
        except Exception as e:
            log.warning("operator %s ga yuborib bo'lmadi: %s", op_id, e)
            await self.disconnect(op_id, ws)
            return False


manager = Manager()
