#!/bin/bash
# 8-bosqich (1-qism): kunlik zaxira. Ishlatish: sudo bash step8-backup.sh /tmp/backup
#  - /opt/callrec/backup.sh + systemd timer (har kuni 12:30, Persistent)
#  - /data/backups/db (callrec:callrec 750)
#  - server_admin 'callrec' guruhiga qo'shiladi: Windows'dagi backup-pull.ps1 yozuvlar va zaxiralarni
#    sudo'siz (faqat o'qish) olib ketishi uchun.
set -euo pipefail
SRC=${1:-/tmp/backup}
install -o root -g root -m 755 "$SRC/callrec-backup.sh" /opt/callrec/backup.sh
install -o root -g root -m 644 "$SRC/callrec-backup.service" /etc/systemd/system/callrec-backup.service
install -o root -g root -m 644 "$SRC/callrec-backup.timer" /etc/systemd/system/callrec-backup.timer
install -d -o callrec -g callrec -m 750 /data/backups /data/backups/db
usermod -aG callrec server_admin
systemctl daemon-reload
systemctl enable --now callrec-backup.timer
systemctl start callrec-backup.service
journalctl -u callrec-backup.service -n 3 --no-pager -o cat
systemctl list-timers callrec-backup.timer --no-pager | head -n 2
echo STEP8-BACKUP-FINISHED
