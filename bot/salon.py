"""Заготовка под салоны: несколько мастеров, у каждого роль.

Сейчас бот работает так: один мастер - свои данные. Таблицы и права уже есть,
чтобы потом не переделывать базу. В меню это пока не выведено.
"""

OWNER = "owner"    # хозяин салона, видит всё, деньги и отчёты
ADMIN = "admin"    # администратор, ведёт записи всех мастеров, денег не видит
MASTER = "master"  # мастер, видит только своих клиентов и записи

ROLES = (OWNER, ADMIN, MASTER)

PERMISSIONS = {
    OWNER: {"clients.all", "appointments.all", "reports.all", "members.manage", "services.manage"},
    ADMIN: {"clients.all", "appointments.all", "services.manage"},
    MASTER: {"clients.own", "appointments.own", "reports.own"},
}


def can(role: str, action: str) -> bool:
    return action in PERMISSIONS.get(role, set())


async def create_salon(db, title: str, owner_master_id: int) -> int:
    cur = await db.execute("INSERT INTO salons (title) VALUES (?)", (title.strip(),))
    salon_id = cur.lastrowid
    await db.execute(
        "INSERT INTO salon_members (salon_id, master_id, role) VALUES (?, ?, ?)",
        (salon_id, owner_master_id, OWNER),
    )
    await db.commit()
    return salon_id


async def add_member(db, salon_id: int, master_id: int, role: str = MASTER):
    if role not in ROLES:
        raise ValueError(f"нет такой роли: {role}")
    await db.execute(
        "INSERT OR REPLACE INTO salon_members (salon_id, master_id, role) VALUES (?, ?, ?)",
        (salon_id, master_id, role),
    )
    await db.commit()


async def member_role(db, salon_id: int, master_id: int) -> str | None:
    cur = await db.execute(
        "SELECT role FROM salon_members WHERE salon_id = ? AND master_id = ?", (salon_id, master_id)
    )
    row = await cur.fetchone()
    return row["role"] if row else None
