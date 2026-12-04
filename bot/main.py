import asyncio
import logging

from aiogram import Bot, Dispatcher

from bot.config import settings
from bot.db import connect
from bot.handlers import appointments, clients, services, start


async def main():
    logging.basicConfig(level=logging.INFO)
    db = await connect(settings.db_path)
    bot = Bot(settings.bot_token)
    dp = Dispatcher(db=db)
    dp.include_router(start.router)
    dp.include_router(clients.router)
    dp.include_router(services.router)
    dp.include_router(appointments.router)
    try:
        await dp.start_polling(bot)
    finally:
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
