import asyncio
import logging

from aiogram import Bot

from bot import repo
from bot.timeutil import now_local

log = logging.getLogger(__name__)


def reminder_text(a, now) -> str:
    # дневное напоминание может прийти и в тот же день, если записали с утра на вечер
    when = "сегодня" if a["starts_at"][:10] == now.strftime("%Y-%m-%d") else "завтра"
    service = f" ({a['service_title']})" if a["service_title"] else ""
    return f"Напоминаю: {when} в {a['starts_at'][11:16]} у Вас запись{service}. Если планы поменялись, напишите мастеру"


async def tick(bot: Bot, db, now) -> int:
    sent = 0
    for a, kind in await repo.due_reminders(db, now):
        text = reminder_text(a, now)
        try:
            if a["client_tg"]:
                await bot.send_message(a["client_tg"], text)
            else:
                # телеграм клиента не привязан, пусть мастер перешлёт сам
                await bot.send_message(
                    a["master_tg"], f"Клиенту {a['client_name']} можно переслать:\n\n{text}"
                )
        except Exception:
            log.exception("не отправилось напоминание по записи %s", a["id"])
        await repo.mark_reminded(db, a["id"], kind)
        sent += 1
    return sent


async def loop(bot: Bot, db, every: int = 60):
    while True:
        try:
            await tick(bot, db, now_local())
        except Exception:
            log.exception("ошибка в напоминаниях")
        await asyncio.sleep(every)
