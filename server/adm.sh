#!/bin/bash
# Serverdagi admin yordamchisi (sinov uchun). ADMIN_KEY faqat serverda o'qiladi, tashqariga chiqmaydi.
# nginx'ni chetlab to'g'ridan-to'g'ri uvicorn (127.0.0.1:8000) ga murojaat qiladi.
#   adm.sh register "<F.I.Sh>" <ext> <pc>  -> JSON (token bilan)
#   adm.sh start <ext> <raqam> [in|out]     -> {"call_id":...}
#   adm.sh stop <call_id>
#   adm.sh call <call_id>                   -> bazadagi holat
#   adm.sh purge <ext>                      -> shu ext operatorini, qo'ng'iroqlari va fayllarini o'chirish
#   adm.sh last <ext> [n]                   -> operatorning oxirgi n ta qo'ng'iroqi
#   adm.sh ami                              -> AMI ulanish holati
#   adm.sh ami-test-on <user> <secret> | ami-test-off   -> faqat sinov: soxta AMI (127.0.0.1:5038) ni ulash
set -euo pipefail
KEY=$(sudo sed -n 's/^ADMIN_KEY=//p' /opt/callrec/.env)
API=http://127.0.0.1:8000
j() { python3 -c 'import json,sys; print(json.dumps(dict(zip(sys.argv[1::2], sys.argv[2::2]))))' "$@"; }
case "$1" in
  register) curl -s -X POST $API/api/register -H 'Content-Type: application/json' \
              -d "$(j full_name "$2" ext "$3" computer_name "$4" admin_key "$KEY")" ;;
  start)    curl -s -X POST $API/api/calls/start -H "X-Admin-Key: $KEY" -H 'Content-Type: application/json' \
              -d "$(j ext "$2" customer_number "$3" direction "${4:-in}")" ;;
  stop)     curl -s -X POST $API/api/calls/$2/stop -H "X-Admin-Key: $KEY" ;;
  call)     sudo -u callrec psql -d callrec -Atc "select status, coalesce(duration_sec,-1), coalesce(file_size,0), coalesce(file_path,'') from calls where id='$2'" ;;
  purge)    OP=$(sudo -u callrec psql -d callrec -Atc "select id||'|'||folder_name from operators where ext='$2'")
            [ -z "$OP" ] && { echo "yo'q"; exit 0; }
            sudo -u callrec psql -d callrec -qc "delete from audit_log where call_id in (select id from calls where operator_id=${OP%%|*}); delete from calls where operator_id=${OP%%|*}; delete from operators where id=${OP%%|*};"
            sudo rm -rf "/data/recordings/${OP#*|}"; echo "o'chirildi: ${OP#*|}" ;;
  last)     sudo -u callrec psql -d callrec -Atc "select c.id, c.direction, c.customer_number, c.status, coalesce(c.duration_sec,-1), (c.ended_at is not null) from calls c join operators o on o.id=c.operator_id where o.ext='$2' order by c.started_at desc limit ${3:-1}" ;;
  count)    sudo -u callrec psql -d callrec -Atc "select count(*) from calls c join operators o on o.id=c.operator_id where o.ext='$2'" ;;
  ami)      curl -s $API/api/ami -H "X-Admin-Key: $KEY" ;;
  # --- faqat sinov: .env ga soxta AMI (127.0.0.1) sozlamasini vaqtincha qo'shish / qaytarish ---
  ami-test-on)  [ -f /opt/callrec/.env.bak-amitest ] || sudo cp -a /opt/callrec/.env /opt/callrec/.env.bak-amitest
                sudo cp -a /opt/callrec/.env.bak-amitest /opt/callrec/.env
                printf 'AMI_HOST=127.0.0.1\nAMI_PORT=5038\nAMI_USER=%s\nAMI_SECRET=%s\n' "$2" "$3" | sudo tee -a /opt/callrec/.env >/dev/null
                sudo systemctl restart callrec; sleep 3; echo "ami-test yoqildi" ;;
  ami-test-off) if [ -f /opt/callrec/.env.bak-amitest ]; then sudo mv /opt/callrec/.env.bak-amitest /opt/callrec/.env; fi
                sudo systemctl restart callrec; sleep 3; echo "ami-test o'chirildi" ;;
  *) echo "noma'lum buyruq"; exit 2 ;;
esac
