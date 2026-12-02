from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, db):
    user = message.from_user
    await db.execute(
        "INSERT OR IGNORE INTO masters (tg_id, name) VALUES (?, ?)",
        (user.id, user.full_name),
    )
    await db.commit()
    await message.answer(
        f"Привет, {user.first_name}! Это твоя записная книжка мастера: "
        "клиенты, записи, оплаты. Пока что тут мало что есть, но скоро будет)"
    )
