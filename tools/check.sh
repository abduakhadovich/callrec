#!/bin/bash
echo "== tizim"; hostnamectl --static; uptime -p; lsb_release -ds; uname -r
echo "== tarmoq"; ip -4 -br addr show enp0s3; ip -4 -br addr show enp0s8 2>/dev/null
echo "== IP to'qnashuvi (24 soat)"; journalctl -t callrec-ipcheck --since "24 hours ago" --no-pager -o short | tail -n 3; systemctl is-active callrec-ipcheck.timer
echo "== disk"; df -h / /data | tail -n 2
echo "== xizmatlar"; systemctl is-active postgresql nginx callrec ssh; systemctl is-enabled callrec
echo "== health"; curl -sk https://127.0.0.1/api/health; echo
echo "== baza"; sudo -u callrec psql -d callrec -Atc "select 'operators='||(select count(*) from operators)||' calls='||(select count(*) from calls)||' audit='||(select count(*) from audit_log)"
echo "== yozuvlar"; sudo find /data/recordings -type f | wc -l
echo "== firewall"; sudo ufw status | head -n 6
echo "== sudo"; sudo cat /etc/sudoers.d/server_admin
echo "== sertifikat"; sudo openssl x509 -in /etc/ssl/callrec/callrec.crt -noout -enddate
echo "== .env kalitlari (qiymatsiz)"; sudo sed 's/=.*/=***/' /opt/callrec/.env
echo "== yangilanishlar"; apt list --upgradable 2>/dev/null | tail -n +2 | wc -l
echo "== xatolar (oxirgi 24 soat)"; sudo journalctl -u callrec --since "24 hours ago" -p warning --no-pager | tail -n 5
echo "== kod versiyasi"; ls -la /opt/callrec/app/; sudo sha256sum /opt/callrec/app/*.py | cut -c1-16
echo "== zaxira"; sudo ls -lt /data/backups/db | sed -n 2,3p; systemctl list-timers callrec-backup.timer --no-pager | sed -n 2p
