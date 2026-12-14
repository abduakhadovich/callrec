#!/bin/bash
# CallRec - 2-bosqich: ma'lumotlar bazasi
# Parol ishlatilmaydi: callrec tizim foydalanuvchisi bazaga unix-socket (peer) orqali ulanadi.
set -euo pipefail

sudo -u postgres psql -v ON_ERROR_STOP=1 -q <<'SQL'
DO $$BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'callrec') THEN
    CREATE ROLE callrec LOGIN;
  END IF;
END$$;
SQL

if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='callrec'" | grep -q 1; then
  sudo -u postgres createdb -O callrec callrec
fi

chmod 644 /tmp/schema.sql
sudo -u callrec psql -d callrec -v ON_ERROR_STOP=1 -q -f /tmp/schema.sql

echo "--- \\dt ---"
sudo -u callrec psql -d callrec -c '\dt'

echo "--- test insert (rollback) ---"
sudo -u callrec psql -d callrec -v ON_ERROR_STOP=1 <<'SQL'
BEGIN;
INSERT INTO operators(full_name, folder_name, ext, token_hash)
  VALUES ('Test', 'Test_folder', '999', 'x') RETURNING id;
INSERT INTO calls(operator_id, customer_number, direction, started_at)
  VALUES (currval('operators_id_seq'), '998901234567', 'in', now()) RETURNING id, status;
ROLLBACK;
SQL

echo "--- auth ---"
grep -E '^local' /etc/postgresql/16/main/pg_hba.conf
sudo -u postgres psql -tAc "SHOW listen_addresses"
rm -f /tmp/schema.sql
echo "STEP2-FINISHED"
