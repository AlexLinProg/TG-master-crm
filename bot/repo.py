import secrets
from datetime import date, datetime, timedelta

import aiosqlite

TIME_FMT = "%Y-%m-%d %H:%M"


async def ensure_master(db: aiosqlite.Connection, tg_id: int, name: str = "") -> int:
    await db.execute("INSERT OR IGNORE INTO masters (tg_id, name) VALUES (?, ?)", (tg_id, name))
    cur = await db.execute("SELECT id FROM masters WHERE tg_id = ?", (tg_id,))
    row = await cur.fetchone()
    await db.commit()
    return row["id"]


async def set_tax_rate(db, master_id: int, rate: int):
    await db.execute("UPDATE masters SET tax_rate = ? WHERE id = ?", (rate, master_id))
    await db.commit()


# клиенты

async def add_client(db, master_id: int, name: str, phone: str = "", notes: str = "") -> int:
    cur = await db.execute(
        "INSERT INTO clients (master_id, name, phone, notes) VALUES (?, ?, ?, ?)",
        (master_id, name.strip(), phone.strip(), notes.strip()),
    )
    await db.commit()
    return cur.lastrowid


async def list_clients(db, master_id: int):
    cur = await db.execute(
        "SELECT * FROM clients WHERE master_id = ? ORDER BY name COLLATE NOCASE", (master_id,)
    )
    return await cur.fetchall()


async def get_client(db, master_id: int, client_id: int):
    # master_id везде, чтобы мастер не увидел чужого клиента по id
    cur = await db.execute(
        "SELECT * FROM clients WHERE id = ? AND master_id = ?", (client_id, master_id)
    )
    return await cur.fetchone()


async def find_clients(db, master_id: int, query: str):
    q = f"%{query.strip().lower()}%"
    digits = "".join(ch for ch in query if ch.isdigit())
    cur = await db.execute(
        "SELECT * FROM clients WHERE master_id = ? AND (py_lower(name) LIKE ? OR (? != '' AND "
        "replace(replace(replace(replace(phone,' ',''),'-',''),'(',''),')','') LIKE ?)) "
        "ORDER BY name COLLATE NOCASE",
        (master_id, q, digits, f"%{digits}%"),
    )
    return await cur.fetchall()


async def set_client_notes(db, master_id: int, client_id: int, notes: str):
    await db.execute(
        "UPDATE clients SET notes = ? WHERE id = ? AND master_id = ?",
        (notes.strip(), client_id, master_id),
    )
    await db.commit()


async def client_invite(db, master_id: int, client_id: int) -> str:
    """код для ссылки t.me/bot?start=<код>, по нему клиент привязывает свой телеграм"""
    c = await get_client(db, master_id, client_id)
    if c["invite"]:
        return c["invite"]
    code = secrets.token_urlsafe(8)
    await db.execute("UPDATE clients SET invite = ? WHERE id = ?", (code, client_id))
    await db.commit()
    return code


async def link_client(db, code: str, tg_id: int):
    cur = await db.execute(
        "SELECT c.*, m.name AS master_name FROM clients c JOIN masters m ON m.id = c.master_id "
        "WHERE c.invite = ?", (code,)
    )
    c = await cur.fetchone()
    if not c:
        return None
    await db.execute("UPDATE clients SET tg_id = ? WHERE id = ?", (tg_id, c["id"]))
    await db.commit()
    return c


# услуги. цены в рублях целым числом, копейки мастерам не нужны

async def add_service(db, master_id: int, title: str, price: int, duration_min: int = 60) -> int:
    cur = await db.execute(
        "INSERT INTO services (master_id, title, price, duration_min) VALUES (?, ?, ?, ?)",
        (master_id, title.strip(), price, duration_min),
    )
    await db.commit()
    return cur.lastrowid


async def list_services(db, master_id: int):
    cur = await db.execute(
        "SELECT * FROM services WHERE master_id = ? AND archived = 0 ORDER BY title COLLATE NOCASE",
        (master_id,),
    )
    return await cur.fetchall()


async def get_service(db, master_id: int, service_id: int):
    cur = await db.execute(
        "SELECT * FROM services WHERE id = ? AND master_id = ?", (service_id, master_id)
    )
    return await cur.fetchone()


async def archive_service(db, master_id: int, service_id: int):
    # не удаляем, чтобы старые записи не потеряли услугу
    await db.execute(
        "UPDATE services SET archived = 1 WHERE id = ? AND master_id = ?", (service_id, master_id)
    )
    await db.commit()


# записи. status: planned, done, cancelled, no_show

async def add_appointment(db, master_id: int, client_id: int, service_id: int | None,
                          starts_at: datetime, price: int) -> int:
    cur = await db.execute(
        "INSERT INTO appointments (master_id, client_id, service_id, starts_at, price) "
        "VALUES (?, ?, ?, ?, ?)",
        (master_id, client_id, service_id, starts_at.strftime(TIME_FMT), price),
    )
    await db.commit()
    return cur.lastrowid


async def appointments_for_day(db, master_id: int, day: date):
    start = datetime.combine(day, datetime.min.time())
    end = start + timedelta(days=1)
    cur = await db.execute(
        "SELECT a.*, c.name AS client_name, s.title AS service_title FROM appointments a "
        "JOIN clients c ON c.id = a.client_id LEFT JOIN services s ON s.id = a.service_id "
        "WHERE a.master_id = ? AND a.starts_at >= ? AND a.starts_at < ? AND a.status != 'cancelled' "
        "ORDER BY a.starts_at",
        (master_id, start.strftime(TIME_FMT), end.strftime(TIME_FMT)),
    )
    return await cur.fetchall()


async def set_appointment_status(db, master_id: int, appointment_id: int, status: str):
    await db.execute(
        "UPDATE appointments SET status = ? WHERE id = ? AND master_id = ?",
        (status, appointment_id, master_id),
    )
    await db.commit()


async def client_history(db, master_id: int, client_id: int, limit: int = 5):
    cur = await db.execute(
        "SELECT a.*, s.title AS service_title FROM appointments a "
        "LEFT JOIN services s ON s.id = a.service_id "
        "WHERE a.master_id = ? AND a.client_id = ? AND a.status = 'done' "
        "ORDER BY a.starts_at DESC LIMIT ?",
        (master_id, client_id, limit),
    )
    return await cur.fetchall()


async def due_reminders(db, now: datetime):
    """записи, по которым пора напомнить: (запись, 'day' или '2h')"""
    cur = await db.execute(
        "SELECT a.*, c.name AS client_name, c.tg_id AS client_tg, s.title AS service_title, "
        "m.tg_id AS master_tg FROM appointments a "
        "JOIN clients c ON c.id = a.client_id JOIN masters m ON m.id = a.master_id "
        "LEFT JOIN services s ON s.id = a.service_id "
        "WHERE a.status = 'planned' AND a.starts_at > ? AND a.starts_at <= ? "
        "AND (a.reminded_day = 0 OR a.reminded_2h = 0)",
        (now.strftime(TIME_FMT), (now + timedelta(days=1)).strftime(TIME_FMT)),
    )
    result = []
    for a in await cur.fetchall():
        starts = datetime.strptime(a["starts_at"], TIME_FMT)
        if not a["reminded_2h"] and starts - now <= timedelta(hours=2):
            result.append((a, "2h"))
        elif not a["reminded_day"] and starts - now > timedelta(hours=2):
            result.append((a, "day"))
    return result


async def mark_reminded(db, appointment_id: int, kind: str):
    # если записали меньше чем за 2 часа, дневное напоминание уже не нужно
    sql = {
        "day": "UPDATE appointments SET reminded_day = 1 WHERE id = ?",
        "2h": "UPDATE appointments SET reminded_day = 1, reminded_2h = 1 WHERE id = ?",
    }[kind]
    await db.execute(sql, (appointment_id,))
    await db.commit()


# оплаты. долг = сколько стоили визиты (status done) минус сколько заплатили

async def add_payment(db, master_id: int, client_id: int, amount: int, paid_at: datetime,
                      appointment_id: int | None = None) -> int:
    cur = await db.execute(
        "INSERT INTO payments (master_id, client_id, appointment_id, amount, paid_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (master_id, client_id, appointment_id, amount, paid_at.strftime(TIME_FMT)),
    )
    await db.commit()
    return cur.lastrowid


async def get_appointment(db, master_id: int, appointment_id: int):
    cur = await db.execute(
        "SELECT * FROM appointments WHERE id = ? AND master_id = ?", (appointment_id, master_id)
    )
    return await cur.fetchone()


DEBT_SQL = (
    "SELECT c.id, c.name, "
    "(SELECT COALESCE(SUM(price), 0) FROM appointments WHERE client_id = c.id AND status = 'done') - "
    "(SELECT COALESCE(SUM(amount), 0) FROM payments WHERE client_id = c.id) AS debt "
    "FROM clients c WHERE c.master_id = ?"
)


async def client_debt(db, master_id: int, client_id: int) -> int:
    cur = await db.execute(DEBT_SQL + " AND c.id = ?", (master_id, client_id))
    row = await cur.fetchone()
    return row["debt"] if row else 0


async def debtors(db, master_id: int):
    cur = await db.execute(f"SELECT * FROM ({DEBT_SQL}) WHERE debt > 0 ORDER BY debt DESC", (master_id,))
    return await cur.fetchall()
