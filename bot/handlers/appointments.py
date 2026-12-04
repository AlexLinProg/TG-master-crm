from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot import repo
from bot.keyboards import BookCb, ClientCb, main_menu, pick_service
from bot.timeutil import now_local, parse_when

router = Router()


class Book(StatesGroup):
    service = State()
    when = State()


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
