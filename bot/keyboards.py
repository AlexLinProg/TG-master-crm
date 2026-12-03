from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_CLIENTS = "Клиенты"
BTN_ADD_CLIENT = "Новый клиент"


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_CLIENTS), KeyboardButton(text=BTN_ADD_CLIENT)],
        ],
        resize_keyboard=True,
    )
