from datetime import timedelta

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot import repo
from bot.keyboards import BTN_DAY, ApptCb, BookCb, ClientCb, PayCb, day_kb, main_menu, pay_kb, pick_service
from bot.timeutil import now_local, parse_when

router = Router()


class Book(StatesGroup):
    service = State()
    when = State()


class Pay(StatesGroup):
    amount = State()


@router.callback_query(ClientCb.filter(F.action == "book"))
async def book_start(call: CallbackQuery, callback_data: ClientCb, state: FSMContext, db):
    master_id = await repo.ensure_master(db, call.from_user.id)
    services = await repo.list_services(db, master_id)
    if not services:
        await call.answer("Сначала добавь хотя бы одну услугу в разделе «Услуги»", show_alert=True)
        return
    await state.set_state(Book.service)
    await state.update_data(client_id=callback_data.id)
    await call.message.answer("Какая услуга?", reply_markup=pick_service(services))
    await call.answer()


@router.callback_query(Book.service, BookCb.filter())
async def book_service(call: CallbackQuery, callback_data: BookCb, state: FSMContext):
    await state.update_data(service_id=callback_data.service_id)
    await state.set_state(Book.when)
    await call.message.answer("Когда? Например: завтра 14:30 или 05.12 11:00")
    await call.answer()


@router.message(Book.when, F.text)
async def book_when(message: Message, state: FSMContext, db):
    when = parse_when(message.text, now_local())
    if not when:
        await message.answer("Не понял дату( Попробуй так: 05.12 14:30")
        return
    data = await state.get_data()
    master_id = await repo.ensure_master(db, message.from_user.id)
    service = await repo.get_service(db, master_id, data["service_id"])
    client = await repo.get_client(db, master_id, data["client_id"])
    if not service or not client:
        await state.clear()
        await message.answer("Что-то пропало, попробуй ещё раз", reply_markup=main_menu())
        return
    await repo.add_appointment(db, master_id, client["id"], service["id"], when, service["price"])
    await state.clear()
    await message.answer(
        f"Записал: {client['name']}, {service['title']}, {when:%d.%m в %H:%M}",
        reply_markup=main_menu(),
    )


STATUS_MARK = {"planned": "", "done": " (пришёл)", "no_show": " (не пришёл)"}
WEEKDAYS = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]


async def day_view(db, tg_id: int, shift: int):
    master_id = await repo.ensure_master(db, tg_id)
    day = now_local().date() + timedelta(days=shift)
    items = await repo.appointments_for_day(db, master_id, day)
    lines = [f"{day:%d.%m} {WEEKDAYS[day.weekday()]}"]
    if not items:
        lines.append("записей нет")
    for a in items:
        lines.append(
            f"{a['starts_at'][11:16]} {a['client_name']} - {a['service_title'] or 'без услуги'}, "
            f"{a['price']} ₽{STATUS_MARK.get(a['status'], '')}"
        )
    return "\n".join(lines), day_kb(items, shift)


@router.message(StateFilter(None), F.text == BTN_DAY)
@router.message(StateFilter(None), Command("today"))
async def show_today(message: Message, db):
    text, kb = await day_view(db, message.from_user.id, 0)
    await message.answer(text, reply_markup=kb)


@router.callback_query(ApptCb.filter(F.action == "day"))
async def show_day(call: CallbackQuery, callback_data: ApptCb, db):
    text, kb = await day_view(db, call.from_user.id, callback_data.shift)
    await call.message.edit_text(text, reply_markup=kb)
    await call.answer()


@router.callback_query(ApptCb.filter(F.action.in_({"done", "no_show", "cancel"})))
async def change_status(call: CallbackQuery, callback_data: ApptCb, db):
    master_id = await repo.ensure_master(db, call.from_user.id)
    status = "cancelled" if callback_data.action == "cancel" else callback_data.action
    await repo.set_appointment_status(db, master_id, callback_data.id, status)
    text, kb = await day_view(db, call.from_user.id, callback_data.shift)
    await call.message.edit_text(text, reply_markup=kb)
    await call.answer("Готово")
    if status == "done":
        a = await repo.get_appointment(db, master_id, callback_data.id)
        if a and a["price"] > 0:
            await call.message.answer("Как с оплатой?", reply_markup=pay_kb(a["id"], a["price"]))


@router.callback_query(PayCb.filter(F.action.in_({"full", "debt"})))
async def pay_quick(call: CallbackQuery, callback_data: PayCb, db):
    master_id = await repo.ensure_master(db, call.from_user.id)
    a = await repo.get_appointment(db, master_id, callback_data.id)
    if not a:
        await call.answer("Запись не найдена", show_alert=True)
        return
    if callback_data.action == "full":
        await repo.add_payment(db, master_id, a["client_id"], a["price"], now_local(), a["id"])
        await call.message.edit_text(f"Записал оплату {a['price']} ₽")
    else:
        await call.message.edit_text(f"Записал в долг {a['price']} ₽")
    await call.answer()


@router.callback_query(PayCb.filter(F.action == "other"))
async def pay_other(call: CallbackQuery, callback_data: PayCb, state: FSMContext):
    await state.set_state(Pay.amount)
    await state.update_data(appointment_id=callback_data.id)
    await call.message.answer("Сколько заплатил? Просто число")
    await call.answer()


@router.message(Pay.amount, F.text)
async def pay_amount(message: Message, state: FSMContext, db):
    amount = message.text.strip().replace(" ", "")
    if not amount.isdigit():
        await message.answer("Нужно число, например 1200")
        return
    data = await state.get_data()
    master_id = await repo.ensure_master(db, message.from_user.id)
    a = await repo.get_appointment(db, master_id, data["appointment_id"])
    await state.clear()
    if not a:
        await message.answer("Запись не найдена", reply_markup=main_menu())
        return
    await repo.add_payment(db, master_id, a["client_id"], int(amount), now_local(), a["id"])
    debt = await repo.client_debt(db, master_id, a["client_id"])
    tail = f", долг клиента {debt} ₽" if debt > 0 else ""
    await message.answer(f"Записал оплату {amount} ₽{tail}", reply_markup=main_menu())
