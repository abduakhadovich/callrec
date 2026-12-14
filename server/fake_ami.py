#!/usr/bin/env python3
"""Sinov uchun soxta Asterisk AMI server (faqat python3 stdlib). Haqiqiy ATS o'rnini bosmaydi!

    python3 fake_ami.py serve <user> <secret>      # 127.0.0.1:5038 (AMI) va 127.0.0.1:5039 (boshqaruv)
    python3 fake_ami.py send '<json>'              # ssenariyni ishga tushirish
Ssenariylar (json "s"):
    {"s":"in","ext":"9906","number":"+998901234567","talk":5}   kiruvchi: trunk -> operator, javob, gaplashish, uzish
    {"s":"out","ext":"9906","number":"+998712000000","talk":5}  chiquvchi: operator -> trunk
    {"s":"internal","ext":"9906","to":"9907","talk":5}          ichki: operator -> boshqa ichki raqam
    {"s":"noanswer","ext":"9906","number":"+998900000000"}      javobsiz (ko'prik yo'q) - yozilmasligi kerak
    {"s":"in_drop","ext":"9906","number":"+998901234567","talk":4}  gaplashish paytida AMI ulanishi uziladi
Hodisalar Asterisk 12+ formatida: BridgeEnter / BridgeLeave / Hangup (Uniqueid, Linkedid, CallerIDNum ...).
"""
import asyncio
import itertools
import json
import sys
import time

clients = set()
seq = itertools.count(1)


def fmt(d):
    return ("".join(f"{k}: {v}\r\n" for k, v in d.items()) + "\r\n").encode()


async def emit(ev):
    for w in list(clients):
        try:
            w.write(fmt(ev)); await w.drain()
        except Exception:
            clients.discard(w)


def chan(tech_ext):
    n = next(seq)
    return {"Channel": f"PJSIP/{tech_ext}-{n:08x}", "Uniqueid": f"{time.time():.0f}.{n}"}


def base(c, linked, cid, conn="", exten=""):
    return {"Channel": c["Channel"], "Uniqueid": c["Uniqueid"], "Linkedid": linked, "CallerIDNum": cid,
            "CallerIDName": "<unknown>", "ConnectedLineNum": conn, "Exten": exten, "Context": "from-internal"}


async def call(a, b, a_cid, b_cid, b_exten, talk, drop=False, answer=True):
    """a - qo'ng'iroqni boshlagan kanal, b - qabul qilgan kanal."""
    linked = a["Uniqueid"]
    ea = base(a, linked, a_cid, conn=b_cid, exten=b_exten)
    eb = base(b, linked, b_cid, conn=a_cid, exten=b_exten)
    await emit({"Event": "Newchannel", **ea}); await emit({"Event": "Newchannel", **eb})
    await asyncio.sleep(1)  # jiringlash
    if answer:
        bridge = f"br-{next(seq)}"
        for e in (ea, eb):
            await emit({"Event": "BridgeEnter", "BridgeUniqueid": bridge, "BridgeType": "basic",
                        "BridgeNumChannels": "1" if e is ea else "2", **e})
        await asyncio.sleep(talk)
        if drop:
            for w in list(clients):  # ATS bilan aloqa uzildi: hech qanday Hangup kelmaydi
                w.close()
            clients.clear()
            return
        for e in (eb, ea):
            await emit({"Event": "BridgeLeave", "BridgeUniqueid": bridge, **e})
    for e in (eb, ea):
        await emit({"Event": "Hangup", "Cause": "16", "Cause-txt": "Normal Clearing", **e})


async def scenario(d):
    s, talk = d["s"], float(d.get("talk", 5))
    op = chan(d["ext"])
    if s in ("in", "in_drop"):
        trunk = chan("trunk")
        await call(trunk, op, d["number"], d["ext"], d["ext"], talk, drop=(s == "in_drop"))
    elif s == "out":
        trunk = chan("trunk")
        await call(op, trunk, d["ext"], d["number"], d["number"], talk)
    elif s == "internal":
        other = chan(d["to"])
        await call(op, other, d["ext"], d["to"], d["to"], talk)
    elif s == "noanswer":
        trunk = chan("trunk")
        await call(trunk, op, d["number"], d["ext"], d["ext"], 0, answer=False)


async def ami_conn(reader, writer, user, secret):
    writer.write(b"Asterisk Call Manager/9.0.0 (fake)\r\n"); await writer.drain()
    msg = {}
    try:
        while True:
            line = await reader.readline()
            if not line:
                break
            line = line.decode().rstrip("\r\n")
            if line:
                k, _, v = line.partition(":"); msg[k.strip()] = v.strip(); continue
            act, aid = msg.get("Action", ""), msg.get("ActionID", "")
            if act == "Login":
                ok = msg.get("Username") == user and msg.get("Secret") == secret
                writer.write(fmt({"Response": "Success" if ok else "Error", "ActionID": aid,
                                  "Message": "Authentication accepted" if ok else "Authentication failed"}))
                await writer.drain()
                if not ok:
                    break
                clients.add(writer)
                writer.write(fmt({"Event": "FullyBooted", "Privilege": "system,all", "Status": "Fully Booted"}))
            elif act == "Ping":
                writer.write(fmt({"Response": "Success", "Ping": "Pong", "ActionID": aid}))
            await writer.drain()
            msg = {}
    finally:
        clients.discard(writer)
        writer.close()


async def control(reader, writer):
    d = json.loads((await reader.readline()).decode())
    writer.write(f"ok {len(clients)}\n".encode()); await writer.drain(); writer.close()
    await scenario(d)


async def serve(user, secret):
    s1 = await asyncio.start_server(lambda r, w: ami_conn(r, w, user, secret), "127.0.0.1", 5038)
    s2 = await asyncio.start_server(control, "127.0.0.1", 5039)
    print("fake AMI: 127.0.0.1:5038, boshqaruv 5039", flush=True)
    async with s1, s2:
        await asyncio.gather(s1.serve_forever(), s2.serve_forever())


async def send(js):
    r, w = await asyncio.open_connection("127.0.0.1", 5039)
    w.write(js.encode() + b"\n"); await w.drain()
    print((await r.readline()).decode().strip())


if __name__ == "__main__":
    if sys.argv[1] == "serve":
        asyncio.run(serve(sys.argv[2], sys.argv[3]))
    else:
        asyncio.run(send(sys.argv[2]))
