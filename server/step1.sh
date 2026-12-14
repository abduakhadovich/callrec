#!/bin/bash
# CallRec - 1-bosqich: server kompyuterni tayyorlash
set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive

# Server nomi
hostnamectl set-hostname callrec-server
sed -i '/^127\.0\.1\.1/d' /etc/hosts
echo "127.0.1.1 callrec-server" >> /etc/hosts

# Vaqt zonasi (fayl nomida vaqt bor)
timedatectl set-timezone Asia/Tashkent

# Yozuvlar diski: /dev/sdb -> /data (faqat bo'sh bo'lsa formatlanadi)
if ! blkid /dev/sdb1 >/dev/null 2>&1; then
  if [ -n "$(lsblk -no FSTYPE /dev/sdb | tr -d '[:space:]')" ]; then
    echo "sdb bo'sh emas, to'xtatildi"; exit 1
  fi
  parted -s /dev/sdb mklabel gpt mkpart data ext4 0% 100%
  sleep 2
  mkfs.ext4 -q -L data /dev/sdb1
fi
mkdir -p /data
UUID=$(blkid -s UUID -o value /dev/sdb1)
grep -q "$UUID" /etc/fstab || echo "UUID=$UUID /data ext4 defaults,noatime 0 2" >> /etc/fstab
systemctl daemon-reload
mountpoint -q /data || mount /data

# Paketlar
apt-get update
apt-get -y upgrade
apt-get install -y python3 python3-venv python3-pip postgresql nginx ffmpeg

# Xizmat foydalanuvchisi va papkalar
id callrec >/dev/null 2>&1 || adduser --system --group --no-create-home callrec
mkdir -p /data/recordings /opt/callrec
chown -R callrec:callrec /data/recordings /opt/callrec
chmod 750 /data/recordings

# Firewall
ufw allow 22/tcp
ufw allow 443/tcp
ufw --force enable

echo "STEP1-FINISHED"
