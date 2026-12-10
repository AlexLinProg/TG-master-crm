from aiogram.types import User

from bot import repo


async def test_start_registers_master(h):
    await h.send("/start")
    assert "Привет, Маша" in h.texts()[-1]
    cur = await h.db.execute("SELECT COUNT(*) FROM masters WHERE tg_id = ?", (h.master.id,))
    assert (await cur.fetchone())[0] == 1


async def test_add_client_and_open_card(h):
    await h.send("/start")
    await h.send("Новый клиент")
    await h.send("Аня")
    await h.send("+7 (XXX) XXX-XX-XX")
    assert h.texts()[-1] == "Добавил: Аня"
    await h.send("Клиенты")
    await h.press(h.button("Аня"))
    assert h.texts()[-1].startswith("Аня")


async def test_cancel_in_the_middle(h):
    await h.send("Новый клиент")
    await h.send("/cancel")
    await h.send("Клиенты")
    assert "Клиентов пока нет" in h.texts()[-1]


async def test_full_visit_flow(h):
    await h.send("/start")
    await h.send("/services")
    await h.press(h.button("Добавить услугу"))
    await h.send("Маникюр 1500 90")
    assert "Маникюр - 1500 ₽, 90 мин" in h.texts()[-1]

    await h.send("Новый клиент")
    await h.send("Аня")
    await h.send("-")
    await h.send("Клиенты")
    await h.press(h.button("Аня"))
    await h.press(h.button("Записать"))
    await h.press(h.button("Маникюр"))
    await h.send("сегодня 23:59")
    assert h.texts()[-1].startswith("Записал: Аня, Маникюр")

    await h.send("Записи")
    assert "Аня - Маникюр, 1500 ₽" in h.texts()[-1]
    await h.press(h.button("пришёл"))
    await h.press(h.button("Другая сумма"))
    await h.send("1000")
    assert h.texts()[-1] == "Записал оплату 1000 ₽, долг клиента 500 ₽"

    await h.send("/debts")
    assert "Аня - 500 ₽" in h.texts()[-1]
    await h.send("Отчёт")
    assert "Пришло денег: 1000 ₽" in h.texts()[-1]


async def test_bad_date_asks_again(h):
    mid = await repo.ensure_master(h.db, h.master.id)
    await repo.add_service(h.db, mid, "Стрижка", 800)
    c = await repo.add_client(h.db, mid, "Боря")
    await h.press(f"cl:book:{c}")
    await h.press(h.button("Стрижка"))
    await h.send("в пятницу вечером")
    assert "Не понял дату" in h.texts()[-1]


async def test_client_link(h):
    mid = await repo.ensure_master(h.db, h.master.id, "Маша")
    c = await repo.add_client(h.db, mid, "Аня")
    await h.press(f"cl:invite:{c}")
    link = h.texts()[-1].split()[-1]
    assert link.startswith("https://t.me/test_crm_bot?start=")
    code = link.split("=")[1]
    client = User(id=2002, is_bot=False, first_name="Аня")
    await h.send(f"/start {code}", user=client)
    assert "к мастеру Маша" in h.texts()[-1]
    assert (await repo.get_client(h.db, mid, c))["tg_id"] == 2002


async def test_excel_is_sent(h):
    await h.send("Отчёт")
    await h.press(h.button("Excel"))
    assert type(h.session.calls[-2]).__name__ == "SendDocument"
