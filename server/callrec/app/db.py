"""PostgreSQL bilan ishlash. Parolsiz: callrec tizim foydalanuvchisi unix-socket (peer) orqali ulanadi."""
import os
from contextlib import contextmanager
from datetime import datetime

import psycopg2
import psycopg2.extras
import psycopg2.pool

psycopg2.extras.register_uuid()

DSN = os.environ.get("DB_DSN", "dbname=callrec")
_pool = psycopg2.pool.ThreadedConnectionPool(1, 10, DSN)


@contextmanager
def cursor():
    conn = _pool.getconn()
    try:
        with conn:  # commit yoki rollback
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                yield cur
    finally:
        _pool.putconn(conn)


# ---------- operators ----------

def folder_exists(folder: str) -> bool:
    with cursor() as c:
        c.execute("SELECT 1 FROM operators WHERE folder_name = %s", (folder,))
        return c.fetchone() is not None


def ext_exists(ext: str) -> bool:
    with cursor() as c:
        c.execute("SELECT 1 FROM operators WHERE ext = %s", (ext,))
        return c.fetchone() is not None


def insert_operator(full_name, folder, ext, token_hash, computer_name) -> int:
    with cursor() as c:
        c.execute(
            """INSERT INTO operators (full_name, folder_name, ext, token_hash, computer_name, last_seen)
               VALUES (%s, %s, %s, %s, %s, now()) RETURNING id""",
            (full_name, folder, ext, token_hash, computer_name),
        )
        return c.fetchone()["id"]


def operator_by_token_hash(token_hash: str):
    with cursor() as c:
        c.execute("SELECT * FROM operators WHERE token_hash = %s AND active", (token_hash,))
        return c.fetchone()


def operator_by_ext(ext: str):
    with cursor() as c:
        c.execute("SELECT * FROM operators WHERE ext = %s AND active", (ext,))
        return c.fetchone()


def touch_operator(op_id: int):
    with cursor() as c:
        c.execute("UPDATE operators SET last_seen = now() WHERE id = %s", (op_id,))


def list_operators():
    with cursor() as c:
        c.execute("""SELECT id, full_name, folder_name, ext, computer_name, active, last_seen, created_at
                     FROM operators ORDER BY full_name""")
        return c.fetchall()


# ---------- calls ----------

def create_call(op_id: int, number: str, direction: str, started_at: datetime):
    with cursor() as c:
        c.execute(
            """INSERT INTO calls (operator_id, customer_number, direction, started_at)
               VALUES (%s, %s, %s, %s) RETURNING id, started_at""",
            (op_id, number, direction, started_at),
        )
        return c.fetchone()


def end_call(call_id, ended_at: datetime):
    with cursor() as c:
        c.execute(
            """UPDATE calls
                  SET ended_at = %s,
                      duration_sec = GREATEST(0, EXTRACT(EPOCH FROM (%s - started_at))::int)
                WHERE id = %s AND ended_at IS NULL
            RETURNING id, operator_id, duration_sec""",
            (ended_at, ended_at, call_id),
        )
        return c.fetchone()


def open_calls(op_id: int, hours: int = 12):
    """Operatorning hali tugamagan (stop kelmagan) qo'ng'iroqlari, yoshi soniyalarda."""
    with cursor() as c:
        c.execute(
            """SELECT id, customer_number, direction,
                      EXTRACT(EPOCH FROM (now() - started_at))::int AS age_sec
                 FROM calls
                WHERE operator_id = %s AND ended_at IS NULL
                  AND started_at > now() - make_interval(hours => %s)
                ORDER BY started_at DESC""",
            (op_id, hours),
        )
        return c.fetchall()


def get_call(call_id, op_id: int):
    with cursor() as c:
        c.execute("SELECT * FROM calls WHERE id = %s AND operator_id = %s", (call_id, op_id))
        return c.fetchone()


def get_call_any(call_id):
    with cursor() as c:
        c.execute("SELECT * FROM calls WHERE id = %s", (call_id,))
        return c.fetchone()


def finish_call(call_id, path: str, size: int, sha: str):
    with cursor() as c:
        c.execute(
            """UPDATE calls SET file_path = %s, file_size = %s, sha256 = %s, status = 'saved'
               WHERE id = %s""",
            (path, size, sha, call_id),
        )


def search_calls(date_from=None, date_to=None, operator_id=None, number=None, limit=200, offset=0):
    where, args = [], []
    if date_from:
        where.append("c.started_at >= %s"); args.append(date_from)
    if date_to:
        where.append("c.started_at < %s"); args.append(date_to)
    if operator_id:
        where.append("c.operator_id = %s"); args.append(operator_id)
    if number:
        where.append("c.customer_number LIKE %s"); args.append(f"%{number}%")
    sql = """SELECT c.id, c.started_at, c.ended_at, c.duration_sec, c.customer_number, c.direction,
                    c.status, c.file_size, o.id AS operator_id, o.full_name AS operator
               FROM calls c LEFT JOIN operators o ON o.id = c.operator_id"""
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY c.started_at DESC LIMIT %s OFFSET %s"
    args += [limit, offset]
    with cursor() as c:
        c.execute(sql, args)
        return c.fetchall()


def audit(user_name: str, action: str, call_id=None):
    with cursor() as c:
        c.execute("INSERT INTO audit_log (user_name, action, call_id) VALUES (%s, %s, %s)",
                  (user_name, action, call_id))
