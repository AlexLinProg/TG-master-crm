"""Подписка через Telegram Stars.

ВНИМАНИЕ: пока что нет возможности проверить оплату по-настоящему, поэтому
по умолчанию выключено (BILLING_ENABLED=false) и все пользуются бесплатно.
Код написан по документации Telegram Bot API, но в живую не гонял.
"""
from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import LabeledPrice, Message, PreCheckoutQuery

from bot import repo
from bot.config import settings
from bot.repo import TIME_FMT
from bot.timeutil import now_local

# цена в звёздах, дней доступа
PLANS = {
    "month": {"title": "Месяц", "stars": 150, "days": 30},
}

router = Router()


async def is_active(db, master_id: int, now: datetime) -> bool:
    if not settings.billing_enabled:
        return True
    cur = await db.execute("SELECT paid_until FROM subscriptions WHERE master_id = ?", (master_id,))
    row = await cur.fetchone()
    return bool(row) and row["paid_until"] > now.strftime(TIME_FMT)


async def extend(db, master_id: int, plan: str, now: datetime) -> datetime:
    cur = await db.execute("SELECT paid_until FROM subscriptions WHERE master_id = ?", (master_id,))
    row = await cur.fetchone()
    base = now
    if row and row["paid_until"] > now.strftime(TIME_FMT):
        base = datetime.strptime(row["paid_until"], TIME_FMT)
    until = base + timedelta(days=PLANS[plan]["days"])
    await db.execute(
        "INSERT OR REPLACE INTO subscriptions (master_id, plan, paid_until) VALUES (?, ?, ?)",
        (master_id, plan, until.strftime(TIME_FMT)),
    )
    await db.commit()
    return until


@router.message(Command("subscribe"))
async def subscribe(message: Message):
    plan = PLANS["month"]
    await message.answer_invoice(
        title=f"Подписка: {plan['title']}",
        description="Доступ ко всем функциям бота",
        payload="month",
        currency="XTR",  # звёзды, provider_token не нужен
        prices=[LabeledPrice(label=plan["title"], amount=plan["stars"])],
    )


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=query.invoice_payload in PLANS)


@router.message(F.successful_payment)
async def paid(message: Message, db):
    master_id = await repo.ensure_master(db, message.from_user.id)
    until = await extend(db, master_id, message.successful_payment.invoice_payload, now_local())
    await message.answer(f"Спасибо! Подписка до {until:%d.%m.%Y}")
