"""4-bosqich sinovi: AMI hodisalari -> server -> haqiqiy client -> yozuv serverda.

Haqiqiy ATS o'rniga serverda soxta AMI (server/fake_ami.py) ishga tushiriladi; .env ga vaqtincha
AMI_HOST=127.0.0.1 qo'shiladi va oxirida asl .env qaytariladi. Sinov operatori "Sinov 6" (ext 9906).
    E:\\CallRec-dev\\venv\\Scripts\\python.exe client\\test4.py
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import time

import test6 as t
from test6 import adm, ssh, check, client, cc, EXT

TEST_USER = "callrec-test"
TEST_SECRET = secrets.token_hex(12)  # faqat soxta AMI uchun sinov qiymati


def fake(js: dict):
    return ssh("python3 /tmp/fake_ami.py send '" + json.dumps(js) + "'")


def ami_status():
    return json.loads(adm("ami"))


def wait_ami(connected=True, timeout=40):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if ami_status().get("connected") is connected:
            return True
        time.sleep(1)
    return False


def last_call():
    s = adm("last", EXT).split("|")
    return {"id": s[0], "direction": s[1], "number": s[2], "status": s[3], "duration": int(s[4]),
            "ended": s[5] == "t"} if len(s) == 6 else {}


def run_call(name, js, exp_dir, exp_num, talk):
    print(f"[{name}] {js}")
    pos = t.log_pos()
    n0 = int(adm("count", EXT))
    fake(js)
    started = t.wait_log(pos, "yozish boshlandi", 10)
    check("client yozishni boshladi", started)
    c = last_call()
    ok = t.wait_log(pos, f"yuklandi: {c.get('id')}", talk + 40)
    c = last_call()
    check("bitta yangi qo'ng'iroq yaratildi", int(adm("count", EXT)) == n0 + 1)
    check("yo'nalish va mijoz raqami to'g'ri", c.get("direction") == exp_dir and c.get("number") == exp_num,
          f"{c.get('direction')} {c.get('number')}")
    check("qo'ng'iroq tugadi va yozuv saqlandi", ok and c.get("ended") and c.get("status") == "saved",
          f"{c.get('status')}, {c.get('duration')} s")
    check("davomiylik suhbatga mos", abs(c.get("duration", -9) - talk) <= 2, f"{c.get('duration')} s (kutilgan {talk})")


def main():
    backup = cc.CONFIG.with_suffix(".bak-test4")
    if cc.CONFIG.exists():
        shutil.copy2(cc.CONFIG, backup)
    seen_bak = cc.SEEN.with_suffix(".bak-test4")
    if cc.SEEN.exists():
        cc.SEEN.replace(seen_bak)
    for d in (cc.TMP, cc.QUEUE):
        shutil.rmtree(d, ignore_errors=True)
    here = os.path.dirname(os.path.abspath(__file__))
    for f in ("adm.sh", "fake_ami.py"):
        subprocess.run(["scp", "-q", "-i", t.SSH[2], os.path.join(here, "..", "server", f), f"{t.ADMIN_HOST}:/tmp/{f}"], check=True)
    ssh("sed -i 's/\\r$//' /tmp/adm.sh /tmp/fake_ami.py")
    adm("purge", EXT)
    try:
        # PID fayl bilan boshqariladi (pkill -f shu ssh buyrug'ining o'zini ham o'ldirib qo'yardi)
        ssh("[ -f /tmp/fake_ami.pid ] && kill $(cat /tmp/fake_ami.pid) 2>/dev/null; "
            f"nohup python3 /tmp/fake_ami.py serve {TEST_USER} {TEST_SECRET} >/tmp/fake_ami.log 2>&1 </dev/null & "
            "echo $! > /tmp/fake_ami.pid", check=False)
        time.sleep(1)
        adm("ami-test-on", TEST_USER, TEST_SECRET)
        check("server soxta AMI ga ulandi (login)", wait_ami(True))

        reg = json.loads(adm("register", "Sinov 6", EXT, os.environ.get("COMPUTERNAME", "pc")))
        cc.fetch_server_cert(t.SERVER)
        cc.save_config(t.SERVER, reg["operator_id"], reg["folder"], "Sinov 6", EXT, reg["token"])
        del reg
        client.start()

        run_call("in", {"s": "in", "ext": EXT, "number": "+998901234567", "talk": 5}, "in", "+998901234567", 5)
        run_call("out", {"s": "out", "ext": EXT, "number": "+998712000000", "talk": 4}, "out", "+998712000000", 4)
        run_call("internal", {"s": "internal", "ext": EXT, "to": "9907", "talk": 3}, "out", "9907", 3)

        print("[noanswer] javobsiz qo'ng'iroq va ro'yxatda yo'q ichki raqam yozilmasligi kerak")
        n0, s0 = int(adm("count", EXT)), ami_status()["calls_started"]
        fake({"s": "noanswer", "ext": EXT, "number": "+998900000000"})
        fake({"s": "in", "ext": "5555", "number": "+998901111111", "talk": 1})
        time.sleep(5)
        check("javobsiz qo'ng'iroq yozilmadi", int(adm("count", EXT)) == n0)
        check("ro'yxatda yo'q ichki raqam (5555) uchun qo'ng'iroq yaratilmadi", ami_status()["calls_started"] == s0)

        print("[in_drop] suhbat paytida ATS bilan aloqa uziladi")
        pos = t.log_pos()
        fake({"s": "in_drop", "ext": EXT, "number": "+998901234567", "talk": 4})
        t.wait_log(pos, "yozish boshlandi", 10)
        cid = last_call().get("id")
        ok = t.wait_log(pos, f"yuklandi: {cid}", 40)
        c = last_call()
        check("uzilishda ochiq qo'ng'iroq yopildi va yozuv saqlandi", ok and c.get("ended") and c.get("status") == "saved",
              f"{c.get('status')}, {c.get('duration')} s")
        check("server AMI ga qayta ulandi", wait_ami(True, 40), json.dumps({k: ami_status()[k] for k in ("connected", "last_error")}))

        print("[bad_login] noto'g'ri parol")
        adm("ami-test-on", TEST_USER, "notogri-parol")
        time.sleep(4)
        st = ami_status()
        check("noto'g'ri AMI paroli aniqlanib, holatda ko'rsatildi",
              not st["connected"] and "rad etildi" in (st.get("last_error") or ""), st.get("last_error") or "")

        time.sleep(10)
        left = [p.name for d in (cc.TMP, cc.QUEUE) if d.is_dir() for p in d.rglob("*") if p.is_file()]
        check("client papkasida qoldiq yo'q", not left, ", ".join(left))
    finally:
        client.kill()
        print("tozalash:", adm("ami-test-off"), "|", adm("purge", EXT))
        ssh("[ -f /tmp/fake_ami.pid ] && kill $(cat /tmp/fake_ami.pid); rm -f /tmp/fake_ami.py /tmp/fake_ami.log /tmp/fake_ami.pid /tmp/adm.sh", check=False)
        cc.CONFIG.unlink(missing_ok=True)
        if backup.exists():
            backup.replace(cc.CONFIG)
        cc.SEEN.unlink(missing_ok=True)
        if seen_bak.exists():
            seen_bak.replace(cc.SEEN)
    bad = [r for r in t.results if not r[1]]
    print(f"\nNATIJA: {len(t.results) - len(bad)}/{len(t.results)} o'tdi")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
