import asyncio
import logging

from aiogram import Bot, Dispatcher

from bot import billing, reminders
from bot.config import settings
from bot.db import connect
from bot.handlers import appointments, clients, reports, services, start


def build_dispatcher(db) -> Dispatcher:
    dp = Dispatcher(db=db)
    dp.include_router(start.router)
    dp.include_router(clients.router)
    dp.include_router(services.router)
    dp.include_router(appointments.router)
    dp.include_router(reports.router)
    if settings.billing_enabled:
        dp.include_router(billing.router)
    return dp


async def main():
    logging.basicConfig(level=logging.INFO)
    if not settings.bot_token:
        raise SystemExit("Нет BOT_TOKEN, впиши его в .env")
    db = await connect(settings.db_path)
    bot = Bot(settings.bot_token)
    dp = build_dispatcher(db)
    reminder_task = asyncio.create_task(reminders.loop(bot, db))
    try:
        await dp.start_polling(bot)
    finally:
        reminder_task.cancel()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
