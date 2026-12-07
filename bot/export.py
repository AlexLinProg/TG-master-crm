from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font

from bot.report import Report, report_text
from bot.repo import TIME_FMT


def _sheet(wb, title, header, rows):
    ws = wb.create_sheet(title)
    ws.append(header)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for r in rows:
        ws.append(list(r))
    for col in ws.columns:
        width = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(width + 2, 40)
    return ws


async def build_xlsx(db, master_id: int, r: Report) -> bytes:
    a = datetime.combine(r.start, datetime.min.time()).strftime(TIME_FMT)
    b = datetime.combine(r.end, datetime.min.time()).strftime(TIME_FMT)
    wb = Workbook()
    wb.remove(wb.active)

    summary = wb.create_sheet("Итоги")
    for line in report_text(r).split("\n"):
        summary.append([line])
    summary.column_dimensions["A"].width = 45

    cur = await db.execute(
        "SELECT a.starts_at, c.name, c.phone, COALESCE(s.title, ''), a.price, a.status FROM appointments a "
        "JOIN clients c ON c.id = a.client_id LEFT JOIN services s ON s.id = a.service_id "
        "WHERE a.master_id = ? AND a.starts_at >= ? AND a.starts_at < ? AND a.status != 'cancelled' "
        "ORDER BY a.starts_at",
        (master_id, a, b),
    )
    status = {"done": "пришёл", "no_show": "не пришёл", "planned": "запланировано"}
    visits = [(t, n, p, s, price, status.get(st, st)) for t, n, p, s, price, st in await cur.fetchall()]
    _sheet(wb, "Визиты", ["Когда", "Клиент", "Телефон", "Услуга", "Цена", "Статус"], visits)

    cur = await db.execute(
        "SELECT p.paid_at, c.name, p.amount FROM payments p JOIN clients c ON c.id = p.client_id "
        "WHERE p.master_id = ? AND p.paid_at >= ? AND p.paid_at < ? ORDER BY p.paid_at",
        (master_id, a, b),
    )
    _sheet(wb, "Оплаты", ["Когда", "Клиент", "Сумма"], await cur.fetchall())

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
