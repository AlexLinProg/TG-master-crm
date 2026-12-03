from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from bot import repo
from bot.keyboards import BTN_ADD_CLIENT, main_menu

router = Router()


class AddClient(StatesGroup):
    name = State()
    phone = State()


@router.message(Command("cancel"), ~StateFilter(None))
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Ок, отменил", reply_markup=main_menu())


@router.message(StateFilter(None), F.text == BTN_ADD_CLIENT)
@router.message(StateFilter(None), Command("add"))
async def add_start(message: Message, state: FSMContext):
    await state.set_state(AddClient.name)
    await message.answer("Как зовут клиента? (/cancel - отмена)")


@router.message(AddClient.name, F.text)
async def add_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(AddClient.phone)
    await message.answer("Телефон? Если не знаешь, отправь -")


@router.message(AddClient.phone, F.text)
async def add_phone(message: Message, state: FSMContext, db):
    data = await state.get_data()
    phone = "" if message.text.strip() == "-" else message.text
    master_id = await repo.ensure_master(db, message.from_user.id)
    await repo.add_client(db, master_id, data["name"], phone)
    await state.clear()
    await message.answer(f"Добавил: {data['name']}", reply_markup=main_menu())
