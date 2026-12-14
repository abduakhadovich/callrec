#!/bin/bash
# Kunlik baza zaxirasi (callrec foydalanuvchisi nomidan systemd timer ishga tushiradi).
# Natija: /data/backups/db/callrec_YYYY-MM-DD_HHMM.dump  (pg_dump custom format), 14 kun saqlanadi.
# Tiklash: pg_restore --clean --if-exists -d callrec <fayl>
set -euo pipefail
DIR=/data/backups/db
KEEP_DAYS=14
umask 027
mkdir -p "$DIR"
f="$DIR/callrec_$(date +%F_%H%M).dump"
pg_dump -d callrec -Fc -f "$f.part"
pg_restore -l "$f.part" >/dev/null   # fayl o'qiladimi - tekshiruv
mv "$f.part" "$f"
find "$DIR" -name 'callrec_*.dump' -mtime +$KEEP_DAYS -delete
echo "zaxira tayyor: $f ($(stat -c %s "$f") bayt); yozuvlar: $(find /data/recordings -type f -name '*.mp3' | wc -l) ta, $(du -sh /data/recordings | cut -f1)"
