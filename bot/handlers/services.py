import re

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot import repo
from bot.keyboards import BTN_SERVICES, ServiceCb, services_kb

router = Router()


class AddService(StatesGroup):
    text = State()


def parse_service(text: str):
    """«Маникюр с покрытием 1500 90» -> ("Маникюр с покрытием", 1500, 90). Длительность можно не писать"""
    m = re.match(r"^(.+?)\s+(\d+)(?:\s+(\d+))?\s*$", text.strip())
    if not m:
        return None
    title, price, minutes = m.group(1), int(m.group(2)), int(m.group(3) or 60)
    return title, price, minutes


def services_text(services) -> str:
    if not services:
        return "Услуг пока нет"
    return "\n".join(f"{s['title']} - {s['price']} ₽, {s['duration_min']} мин" for s in services)


@router.message(StateFilter(None), F.text == BTN_SERVICES)
@router.message(StateFilter(None), Command("services"))
async def show_services(message: Message, db):
    master_id = await repo.ensure_master(db, message.from_user.id)
    services = await repo.list_services(db, master_id)
    await message.answer(services_text(services), reply_markup=services_kb(services))


@router.callback_query(ServiceCb.filter(F.action == "add"))
async def add_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddService.text)
    await call.message.answer(
        "Напиши услугу, цену и сколько минут занимает, например:\nМаникюр с покрытием 1500 90"
    )
    await call.answer()


@router.message(AddService.text, F.text)
async def add_save(message: Message, state: FSMContext, db):
    parsed = parse_service(message.text)
    if not parsed:
        await message.answer("Не понял( Нужно так: Стрижка 800 или Стрижка 800 45")
        return
    master_id = await repo.ensure_master(db, message.from_user.id)
    await repo.add_service(db, master_id, *parsed)
    await state.clear()
    services = await repo.list_services(db, master_id)
    await message.answer(services_text(services), reply_markup=services_kb(services))


@router.callback_query(ServiceCb.filter(F.action == "del"))
async def delete(call: CallbackQuery, callback_data: ServiceCb, db):
    master_id = await repo.ensure_master(db, call.from_user.id)
    await repo.archive_service(db, master_id, callback_data.id)
    services = await repo.list_services(db, master_id)
    await call.message.edit_text(services_text(services), reply_markup=services_kb(services))
    await call.answer("Убрал")
