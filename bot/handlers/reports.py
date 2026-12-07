from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from bot import repo, report
from bot.export import build_xlsx
from bot.keyboards import BTN_REPORT, ReportCb, report_kb
from bot.timeutil import now_local

router = Router()


async def report_view(db, tg_id: int, kind: str):
    master_id = await repo.ensure_master(db, tg_id)
    start, end = report.period(kind, now_local().date())
    r = await report.build(db, master_id, start, end)
    return report.report_text(r), report_kb(kind, r.tax_rate)


@router.message(StateFilter(None), F.text == BTN_REPORT)
@router.message(StateFilter(None), Command("report"))
async def show_report(message: Message, db):
    text, kb = await report_view(db, message.from_user.id, "month")
    await message.answer(text, reply_markup=kb)


@router.callback_query(ReportCb.filter(F.action == "show"))
async def switch_period(call: CallbackQuery, callback_data: ReportCb, db):
    text, kb = await report_view(db, call.from_user.id, callback_data.kind)
    if text != call.message.text:
        await call.message.edit_text(text, reply_markup=kb)
    await call.answer()


@router.callback_query(ReportCb.filter(F.action == "tax"))
async def switch_tax(call: CallbackQuery, callback_data: ReportCb, db):
    master_id = await repo.ensure_master(db, call.from_user.id)
    await repo.set_tax_rate(db, master_id, callback_data.rate)
    text, kb = await report_view(db, call.from_user.id, callback_data.kind)
    await call.message.edit_text(text, reply_markup=kb)
    await call.answer(f"Теперь считаю {callback_data.rate} %")


@router.callback_query(ReportCb.filter(F.action == "xlsx"))
async def send_xlsx(call: CallbackQuery, callback_data: ReportCb, db):
    master_id = await repo.ensure_master(db, call.from_user.id)
    start, end = report.period(callback_data.kind, now_local().date())
    r = await report.build(db, master_id, start, end)
    data = await build_xlsx(db, master_id, r)
    name = f"otchet_{start:%Y-%m-%d}.xlsx"
    await call.message.answer_document(BufferedInputFile(data, filename=name))
    await call.answer()
