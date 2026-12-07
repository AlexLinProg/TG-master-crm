import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS masters (
    id INTEGER PRIMARY KEY,
    tg_id INTEGER UNIQUE NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    tax_rate INTEGER NOT NULL DEFAULT 4,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY,
    master_id INTEGER NOT NULL REFERENCES masters(id),
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    tg_id INTEGER,
    invite TEXT UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_clients_master ON clients(master_id);

CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY,
    master_id INTEGER NOT NULL REFERENCES masters(id),
    title TEXT NOT NULL,
    price INTEGER NOT NULL DEFAULT 0,
    duration_min INTEGER NOT NULL DEFAULT 60,
    archived INTEGER NOT NULL DEFAULT 0
);

-- время храню локальное мастера, строкой 'YYYY-MM-DD HH:MM'
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY,
    master_id INTEGER NOT NULL REFERENCES masters(id),
    client_id INTEGER NOT NULL REFERENCES clients(id),
    service_id INTEGER REFERENCES services(id),
    starts_at TEXT NOT NULL,
    price INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'planned',
    reminded_day INTEGER NOT NULL DEFAULT 0,
    reminded_2h INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_appointments_master_time ON appointments(master_id, starts_at);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    master_id INTEGER NOT NULL REFERENCES masters(id),
    client_id INTEGER NOT NULL REFERENCES clients(id),
    appointment_id INTEGER REFERENCES appointments(id),
    amount INTEGER NOT NULL,
    paid_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_payments_master_time ON payments(master_id, paid_at);

-- на вырост: салон с несколькими мастерами. пока что в боте не используется
CREATE TABLE IF NOT EXISTS salons (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS salon_members (
    salon_id INTEGER NOT NULL REFERENCES salons(id),
    master_id INTEGER NOT NULL REFERENCES masters(id),
    role TEXT NOT NULL,
    PRIMARY KEY (salon_id, master_id)
);

CREATE TABLE IF NOT EXISTS subscriptions (
    master_id INTEGER PRIMARY KEY REFERENCES masters(id),
    plan TEXT NOT NULL,
    paid_until TEXT NOT NULL
);
"""


async def connect(path: str) -> aiosqlite.Connection:
    db = await aiosqlite.connect(path)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA foreign_keys = ON")
    # встроенный lower() в sqlite не понимает кириллицу
    await db.create_function("py_lower", 1, lambda v: v.lower() if isinstance(v, str) else v)
    await db.executescript(SCHEMA)
    await db.commit()
    return db
