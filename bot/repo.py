import aiosqlite


async def ensure_master(db: aiosqlite.Connection, tg_id: int, name: str = "") -> int:
    await db.execute("INSERT OR IGNORE INTO masters (tg_id, name) VALUES (?, ?)", (tg_id, name))
    cur = await db.execute("SELECT id FROM masters WHERE tg_id = ?", (tg_id,))
    row = await cur.fetchone()
    await db.commit()
    return row["id"]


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
        "SELECT * FROM clients WHERE master_id = ? AND (lower(name) LIKE ? OR (? != '' AND "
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
