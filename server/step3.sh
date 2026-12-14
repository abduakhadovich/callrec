#!/bin/bash
# CallRec - 3-bosqich: server dasturini o'rnatish. Ishga tushirish: sudo bash step3.sh <yuklangan_papka>
set -euo pipefail
SRC=${1:-/tmp/callrec}
DST=/opt/callrec

# Kod
install -d -o callrec -g callrec $DST/app
install -o callrec -g callrec -m 644 $SRC/app/*.py $DST/app/
install -o callrec -g callrec -m 644 $SRC/requirements.txt $DST/

# venv va kutubxonalar
if [ ! -x $DST/venv/bin/python ]; then
  sudo -u callrec python3 -m venv $DST/venv
fi
sudo -u callrec $DST/venv/bin/pip install -q --upgrade pip
sudo -u callrec $DST/venv/bin/pip install -q -r $DST/requirements.txt

# .env (admin kaliti bir marta yaratiladi, keyin o'zgarmaydi)
if [ ! -f $DST/.env ]; then
  umask 077
  {
    echo "ADMIN_KEY=$(openssl rand -hex 24)"
    echo "DB_DSN=dbname=callrec"
    echo "RECORDINGS_DIR=/data/recordings"
    echo "MAX_UPLOAD_MB=200"
  } > $DST/.env
  chown callrec:callrec $DST/.env
  chmod 600 $DST/.env
fi

# systemd xizmati
install -m 644 $SRC/deploy/callrec.service /etc/systemd/system/callrec.service
systemctl daemon-reload
systemctl enable callrec >/dev/null
systemctl restart callrec

# HTTPS sertifikati (ichki tarmoq uchun o'zimizniki, 10 yil)
install -d -m 755 /etc/ssl/callrec
# (faqat birinchi o'rnatishda; IP almashtirilsa sertifikatni set-lan-ip.sh qayta yaratadi)
LAN_IP=$(cat /etc/callrec-lan-ip 2>/dev/null || echo 192.168.0.250)
if [ ! -f /etc/ssl/callrec/callrec.crt ]; then
  openssl req -x509 -newkey rsa:2048 -sha256 -days 3650 -nodes \
    -keyout /etc/ssl/callrec/callrec.key -out /etc/ssl/callrec/callrec.crt \
    -subj "/CN=callrec-server" \
    -addext "subjectAltName=IP:$LAN_IP,IP:192.168.56.10,DNS:callrec-server" 2>/dev/null
  chmod 600 /etc/ssl/callrec/callrec.key
fi

# nginx
install -m 644 $SRC/deploy/nginx-callrec.conf /etc/nginx/sites-available/callrec
ln -sf /etc/nginx/sites-available/callrec /etc/nginx/sites-enabled/callrec
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl reload nginx

sleep 2
systemctl is-active callrec nginx
curl -sk https://127.0.0.1/api/health
echo
echo "STEP3-FINISHED"
