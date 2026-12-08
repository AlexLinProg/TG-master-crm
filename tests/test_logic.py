from datetime import date, datetime

from bot import reminders, repo, report
from bot.handlers.services import parse_service
from bot.timeutil import parse_when

NOW = datetime(2026, 12, 30, 10, 0)


def test_parse_when():
    assert parse_when("14:30", NOW) == datetime(2026, 12, 30, 14, 30)
    assert parse_when("завтра 9:05", NOW) == datetime(2026, 12, 31, 9, 5)
    assert parse_when("05.01 11:00", NOW) == datetime(2027, 1, 5, 11, 0)  # уже следующий год
    assert parse_when("31.02 10:00", NOW) is None
    assert parse_when("25:00", NOW) is None
    assert parse_when("когда-нибудь", NOW) is None


def test_parse_service():
    assert parse_service("Маникюр с покрытием 1500 90") == ("Маникюр с покрытием", 1500, 90)
    assert parse_service("Стрижка 800") == ("Стрижка", 800, 60)
    assert parse_service("просто текст") is None


async def _visit(db, mid, client, when, price, paid=None):
    a = await repo.add_appointment(db, mid, client, None, when, price)
    await repo.set_appointment_status(db, mid, a, "done")
    if paid:
        await repo.add_payment(db, mid, client, paid, when, a)
    return a


async def test_debt_and_search(db):
    mid = await repo.ensure_master(db, 1)
    anya = await repo.add_client(db, mid, "Аня", "55-01")
    await _visit(db, mid, anya, datetime(2026, 12, 1, 10), 1500, paid=1000)
    assert await repo.client_debt(db, mid, anya) == 500
    assert [r["name"] for r in await repo.debtors(db, mid)] == ["Аня"]
    assert len(await repo.find_clients(db, mid, "АНЯ")) == 1
    assert len(await repo.find_clients(db, mid, "5501")) == 1


async def test_masters_dont_see_each_other(db):
    m1 = await repo.ensure_master(db, 1)
    m2 = await repo.ensure_master(db, 2)
    c = await repo.add_client(db, m1, "Аня")
    assert await repo.get_client(db, m2, c) is None
    assert await repo.list_clients(db, m2) == []


async def test_report(db):
    mid = await repo.ensure_master(db, 1)
    anya = await repo.add_client(db, mid, "Аня")
    borya = await repo.add_client(db, mid, "Боря")
    await _visit(db, mid, anya, datetime(2026, 11, 20, 10), 1500, paid=1500)
    await _visit(db, mid, anya, datetime(2026, 12, 1, 10), 1500, paid=1500)
    await _visit(db, mid, borya, datetime(2026, 12, 2, 10), 800, paid=800)
    start, end = report.period("month", date(2026, 12, 15))
    r = await report.build(db, mid, start, end)
    assert (r.revenue, r.visits, r.avg_check, r.regular, r.new) == (2300, 2, 1150, 1, 1)
    assert r.tax == 92
    await repo.set_tax_rate(db, mid, 6)
    assert (await report.build(db, mid, start, end)).tax == 138


def test_periods():
    assert report.period("week", date(2026, 12, 2)) == (date(2026, 11, 30), date(2026, 12, 7))
    assert report.period("prev_month", date(2026, 1, 15)) == (date(2025, 12, 1), date(2026, 1, 1))


class Sender:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text):
        self.sent.append((chat_id, text))


async def test_reminders_day_and_2h(db):
    mid = await repo.ensure_master(db, 111)
    c = await repo.add_client(db, mid, "Аня")
    await repo.add_appointment(db, mid, c, None, datetime(2026, 12, 3, 14, 0), 1500)
    bot = Sender()
    assert await reminders.tick(bot, db, datetime(2026, 12, 2, 13, 0)) == 0  # больше суток
    assert await reminders.tick(bot, db, datetime(2026, 12, 2, 15, 0)) == 1
    assert await reminders.tick(bot, db, datetime(2026, 12, 2, 16, 0)) == 0  # второй раз не шлёт
    assert await reminders.tick(bot, db, datetime(2026, 12, 3, 12, 0)) == 1
    assert "завтра" in bot.sent[0][1] and "сегодня" in bot.sent[1][1]
    assert bot.sent[0][0] == 111  # клиент не привязан, текст уходит мастеру


async def test_reminder_goes_to_linked_client(db):
    mid = await repo.ensure_master(db, 111)
    c = await repo.add_client(db, mid, "Аня")
    code = await repo.client_invite(db, mid, c)
    await repo.link_client(db, code, 555)
    await repo.add_appointment(db, mid, c, None, datetime(2026, 12, 2, 18, 0), 1500)
    bot = Sender()
    await reminders.tick(bot, db, datetime(2026, 12, 2, 17, 0))
    assert bot.sent[0][0] == 555
