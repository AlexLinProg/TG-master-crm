from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

BTN_CLIENTS = "Клиенты"
BTN_ADD_CLIENT = "Новый клиент"


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_CLIENTS), KeyboardButton(text=BTN_ADD_CLIENT)],
        ],
        resize_keyboard=True,
    )


class ClientCb(CallbackData, prefix="cl"):
    action: str
    id: int


def clients_list(clients) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for c in clients:
        kb.button(text=c["name"], callback_data=ClientCb(action="open", id=c["id"]))
    kb.adjust(2)
    return kb.as_markup()


def client_card(client_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Заметка", callback_data=ClientCb(action="notes", id=client_id))
    return kb.as_markup()
