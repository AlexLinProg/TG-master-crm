from datetime import datetime

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import GetMe, SendDocument, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update, User

from bot.db import connect
from bot.main import build_dispatcher

MASTER = User(id=1001, is_bot=False, first_name="Маша")
CHAT = Chat(id=1001, type="private")

# роутеры в aiogram цепляются только к одному диспетчеру, поэтому он один на все тесты,
# а базу и состояния даём свежие в каждом
DP = build_dispatcher(db=None)


class FakeSession(BaseSession):
    """вместо телеграма: запоминает, что бот хотел отправить"""

    def __init__(self):
        super().__init__()
        self.calls = []

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, GetMe):
            return User(id=42, is_bot=True, first_name="crm", username="test_crm_bot")
        if isinstance(method, (SendMessage, SendDocument)):
            return Message(message_id=len(self.calls), date=datetime.now(), chat=CHAT,
                           text=getattr(method, "text", None))
        return True

    async def stream_content(self, *args, **kwargs):
        yield b""

    async def close(self):
        pass


class Harness:
    def __init__(self, db):
        self.db = db
        self.master = MASTER
        self.session = FakeSession()
        self.bot = Bot("42:TEST", session=self.session)
        self.dp = DP
        DP.fsm.storage = MemoryStorage()
        self._id = 0

    def _next(self):
        self._id += 1
        return self._id

    async def send(self, text: str, user: User = MASTER):
        msg = Message(message_id=self._next(), date=datetime.now(), chat=Chat(id=user.id, type="private"),
                      from_user=user, text=text)
        await self.dp.feed_update(self.bot, Update(update_id=self._next(), message=msg), db=self.db)

    async def press(self, data: str, user: User = MASTER):
        msg = Message(message_id=self._next(), date=datetime.now(), chat=Chat(id=user.id, type="private"),
                      text="...")
        cq = CallbackQuery(id=str(self._next()), from_user=user, chat_instance="x", message=msg, data=data)
        await self.dp.feed_update(self.bot, Update(update_id=self._next(), callback_query=cq), db=self.db)

    def texts(self) -> list[str]:
        return [c.text for c in self.session.calls if getattr(c, "text", None)]

    def last_markup(self):
        for c in reversed(self.session.calls):
            if getattr(c, "reply_markup", None) is not None:
                return c.reply_markup
        return None

    def button(self, label_part: str) -> str:
        """callback_data кнопки из последней клавиатуры по куску текста"""
        for row in self.last_markup().inline_keyboard:
            for b in row:
                if label_part in b.text:
                    return b.callback_data
        raise AssertionError(f"нет кнопки {label_part}")


@pytest.fixture
async def db():
    conn = await connect(":memory:")
    yield conn
    await conn.close()


@pytest.fixture
async def h(db):
    return Harness(db)
