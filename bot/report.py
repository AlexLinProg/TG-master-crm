from dataclasses import dataclass
from datetime import date, datetime, timedelta

from bot.repo import TIME_FMT


@dataclass
class Report:
    start: date
    end: date  # не включительно
    revenue: int  # сколько реально заплатили за период
    visits: int
    visits_sum: int
    regular: int  # клиенты с 2+ визитами за всё время, которые были в этом периоде
    new: int
    tax_rate: int

    @property
    def avg_check(self) -> int:
        return round(self.visits_sum / self.visits) if self.visits else 0

    @property
    def tax(self) -> int:
        # НПД: 4 % с физлиц, 6 % с ИП и компаний. считаем с того, что пришло на руки
        return round(self.revenue * self.tax_rate / 100)


def period(kind: str, today: date) -> tuple[date, date]:
    if kind == "week":
        start = today - timedelta(days=today.weekday())
        return start, start + timedelta(days=7)
    first = today.replace(day=1)
    if kind == "prev_month":
        prev = (first - timedelta(days=1)).replace(day=1)
        return prev, first
    nxt = (first + timedelta(days=32)).replace(day=1)
    return first, nxt


async def build(db, master_id: int, start: date, end: date) -> Report:
    a = datetime.combine(start, datetime.min.time()).strftime(TIME_FMT)
    b = datetime.combine(end, datetime.min.time()).strftime(TIME_FMT)

    cur = await db.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE master_id = ? AND paid_at >= ? AND paid_at < ?",
        (master_id, a, b),
    )
    revenue = (await cur.fetchone())[0]

    cur = await db.execute(
        "SELECT COUNT(*), COALESCE(SUM(price), 0) FROM appointments "
        "WHERE master_id = ? AND status = 'done' AND starts_at >= ? AND starts_at < ?",
        (master_id, a, b),
    )
    visits, visits_sum = await cur.fetchone()

    # для каждого клиента периода смотрим, сколько у него визитов всего и когда был первый
    cur = await db.execute(
        "SELECT client_id, COUNT(*) AS total, MIN(starts_at) AS first FROM appointments "
        "WHERE master_id = ? AND status = 'done' AND client_id IN ("
        "  SELECT client_id FROM appointments WHERE master_id = ? AND status = 'done' "
        "  AND starts_at >= ? AND starts_at < ?) "
        "GROUP BY client_id",
        (master_id, master_id, a, b),
    )
    rows = await cur.fetchall()
    regular = sum(1 for r in rows if r["total"] >= 2)
    new = sum(1 for r in rows if r["first"] >= a)

    cur = await db.execute("SELECT tax_rate FROM masters WHERE id = ?", (master_id,))
    tax_rate = (await cur.fetchone())[0]
    return Report(start, end, revenue, visits, visits_sum, regular, new, tax_rate)


def report_text(r: Report) -> str:
    last = r.end - timedelta(days=1)
    return "\n".join([
        f"Отчёт {r.start:%d.%m} - {last:%d.%m.%Y}",
        f"Пришло денег: {r.revenue} ₽",
        f"Визитов: {r.visits}, средний чек {r.avg_check} ₽",
        f"Постоянных клиентов: {r.regular}, новых: {r.new}",
        f"Отложить на налог ({r.tax_rate} %): {r.tax} ₽",
    ])
