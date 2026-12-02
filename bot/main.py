import asyncio
import logging

from aiogram import Bot, Dispatcher

from bot.config import settings
from bot.db import connect
from bot.handlers import start


async def main():
    logging.basicConfig(level=logging.INFO)
    db = await connect(settings.db_path)
    bot = Bot(settings.bot_token)
    dp = Dispatcher(db=db)
    dp.include_router(start.router)
    try:
        await dp.start_polling(bot)
    finally:
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
