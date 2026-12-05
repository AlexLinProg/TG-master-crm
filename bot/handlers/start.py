from aiogram import Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import Message

from bot import repo
from bot.keyboards import main_menu

router = Router()


@router.message(CommandStart(deep_link=True))
async def start_client(message: Message, command: CommandObject, db):
    c = await repo.link_client(db, command.args, message.from_user.id)
    if not c:
        await message.answer("Ссылка не подошла( Попроси мастера прислать новую")
        return
    await message.answer(
        f"Готово! Теперь сюда будут приходить напоминания о записях к мастеру {c['master_name']}"
    )


@router.message(CommandStart())
async def cmd_start(message: Message, db):
    user = message.from_user
    await repo.ensure_master(db, user.id, user.full_name)
    await message.answer(
        f"Привет, {user.first_name}! Это твоя записная книжка мастера: "
        "клиенты, записи, оплаты. Начни с того, что добавь пару клиентов)",
        reply_markup=main_menu(),
    )
