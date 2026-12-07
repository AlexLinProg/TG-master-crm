from aiogram import F, Router
from aiogram.filters import Command, CommandObject, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot import repo
from bot.timeutil import now_local
from bot.keyboards import BTN_ADD_CLIENT, BTN_CLIENTS, ClientCb, client_card, clients_list, main_menu

router = Router()


class AddClient(StatesGroup):
    name = State()
    phone = State()


class EditNotes(StatesGroup):
    text = State()


class DebtPay(StatesGroup):
    amount = State()


async def card_text(db, c) -> str:
    lines = [c["name"]]
    if c["phone"]:
        lines.append(f"Телефон: {c['phone']}")
    lines.append(f"Заметка: {c['notes'] or 'пусто'}")
    debt = await repo.client_debt(db, c["master_id"], c["id"])
    if debt > 0:
        lines.append(f"Долг: {debt} ₽")
    elif debt < 0:
        lines.append(f"Предоплата: {-debt} ₽")
    visits = await repo.client_history(db, c["master_id"], c["id"])
    if visits:
        lines.append("\nПоследние визиты:")
        for v in visits:
            day = f"{v['starts_at'][8:10]}.{v['starts_at'][5:7]}.{v['starts_at'][2:4]}"
            lines.append(f"{day} {v['service_title'] or 'без услуги'}, {v['price']} ₽")
    return "\n".join(lines)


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


@router.message(StateFilter(None), F.text == BTN_CLIENTS)
@router.message(StateFilter(None), Command("clients"))
async def show_clients(message: Message, db):
    master_id = await repo.ensure_master(db, message.from_user.id)
    clients = await repo.list_clients(db, master_id)
    if not clients:
        await message.answer("Клиентов пока нет. Добавь первого кнопкой «Новый клиент»")
        return
    await message.answer(f"Клиентов: {len(clients)}", reply_markup=clients_list(clients))


@router.callback_query(ClientCb.filter(F.action == "open"))
async def open_client(call: CallbackQuery, callback_data: ClientCb, db):
    master_id = await repo.ensure_master(db, call.from_user.id)
    c = await repo.get_client(db, master_id, callback_data.id)
    if not c:
        await call.answer("Клиент не найден", show_alert=True)
        return
    await call.message.answer(await card_text(db, c), reply_markup=client_card(c["id"]))
    await call.answer()


@router.callback_query(ClientCb.filter(F.action == "notes"))
async def notes_start(call: CallbackQuery, callback_data: ClientCb, state: FSMContext):
    await state.set_state(EditNotes.text)
    await state.update_data(client_id=callback_data.id)
    await call.message.answer("Напиши заметку про клиента (что любит, аллергии и тп). Старая заменится")
    await call.answer()


@router.message(EditNotes.text, F.text)
async def notes_save(message: Message, state: FSMContext, db):
    data = await state.get_data()
    master_id = await repo.ensure_master(db, message.from_user.id)
    await repo.set_client_notes(db, master_id, data["client_id"], message.text)
    await state.clear()
    c = await repo.get_client(db, master_id, data["client_id"])
    await message.answer(await card_text(db, c), reply_markup=client_card(c["id"]))


@router.message(StateFilter(None), Command("find"))
async def find(message: Message, command: CommandObject, db):
    if not command.args:
        await message.answer("Напиши так: /find Аня или /find 916")
        return
    master_id = await repo.ensure_master(db, message.from_user.id)
    found = await repo.find_clients(db, master_id, command.args)
    if not found:
        await message.answer("Никого не нашёл")
        return
    await message.answer(f"Нашёл: {len(found)}", reply_markup=clients_list(found))


@router.callback_query(ClientCb.filter(F.action == "invite"))
async def invite(call: CallbackQuery, callback_data: ClientCb, db):
    master_id = await repo.ensure_master(db, call.from_user.id)
    if not await repo.get_client(db, master_id, callback_data.id):
        await call.answer("Клиент не найден", show_alert=True)
        return
    code = await repo.client_invite(db, master_id, callback_data.id)
    me = await call.bot.me()
    await call.message.answer(
        "Отправь клиенту эту ссылку. Когда он нажмёт Start, напоминания о записи будут приходить ему сами:\n"
        f"https://t.me/{me.username}?start={code}"
    )
    await call.answer()


@router.callback_query(ClientCb.filter(F.action == "pay"))
async def debt_pay_start(call: CallbackQuery, callback_data: ClientCb, state: FSMContext):
    await state.set_state(DebtPay.amount)
    await state.update_data(client_id=callback_data.id)
    await call.message.answer("Сколько внёс клиент? Просто число")
    await call.answer()


@router.message(DebtPay.amount, F.text)
async def debt_pay_save(message: Message, state: FSMContext, db):
    amount = message.text.strip().replace(" ", "")
    if not amount.isdigit():
        await message.answer("Нужно число, например 500")
        return
    data = await state.get_data()
    master_id = await repo.ensure_master(db, message.from_user.id)
    c = await repo.get_client(db, master_id, data["client_id"])
    await state.clear()
    if not c:
        await message.answer("Клиент не найден", reply_markup=main_menu())
        return
    await repo.add_payment(db, master_id, c["id"], int(amount), now_local())
    await message.answer(await card_text(db, c), reply_markup=client_card(c["id"]))


@router.message(StateFilter(None), Command("debts"))
async def show_debts(message: Message, db):
    master_id = await repo.ensure_master(db, message.from_user.id)
    rows = await repo.debtors(db, master_id)
    if not rows:
        await message.answer("Должников нет)")
        return
    total = sum(r["debt"] for r in rows)
    lines = [f"Должны всего {total} ₽:"] + [f"{r['name']} - {r['debt']} ₽" for r in rows]
    await message.answer("\n".join(lines), reply_markup=clients_list(rows))
