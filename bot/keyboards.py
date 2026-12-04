from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

BTN_CLIENTS = "Клиенты"
BTN_ADD_CLIENT = "Новый клиент"
BTN_SERVICES = "Услуги"


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_CLIENTS), KeyboardButton(text=BTN_ADD_CLIENT)],
            [KeyboardButton(text=BTN_SERVICES)],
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
    kb.button(text="Записать", callback_data=ClientCb(action="book", id=client_id))
    kb.button(text="Заметка", callback_data=ClientCb(action="notes", id=client_id))
    return kb.as_markup()


class ServiceCb(CallbackData, prefix="sv"):
    action: str
    id: int = 0


def services_kb(services) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for s in services:
        kb.button(text=f"Убрать «{s['title']}»", callback_data=ServiceCb(action="del", id=s["id"]))
    kb.button(text="Добавить услугу", callback_data=ServiceCb(action="add"))
    kb.adjust(1)
    return kb.as_markup()


class BookCb(CallbackData, prefix="bk"):
    service_id: int


def pick_service(services) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for s in services:
        kb.button(text=f"{s['title']} ({s['price']} ₽)", callback_data=BookCb(service_id=s["id"]))
    kb.adjust(1)
    return kb.as_markup()
