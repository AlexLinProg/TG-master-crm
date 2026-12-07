from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

BTN_CLIENTS = "Клиенты"
BTN_ADD_CLIENT = "Новый клиент"
BTN_SERVICES = "Услуги"
BTN_DAY = "Записи"
BTN_REPORT = "Отчёт"


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_CLIENTS), KeyboardButton(text=BTN_ADD_CLIENT)],
            [KeyboardButton(text=BTN_DAY), KeyboardButton(text=BTN_SERVICES)],
            [KeyboardButton(text=BTN_REPORT)],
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
    kb.button(text="Внести оплату", callback_data=ClientCb(action="pay", id=client_id))
    kb.button(text="Ссылка для клиента", callback_data=ClientCb(action="invite", id=client_id))
    kb.adjust(2, 1, 1)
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


class ApptCb(CallbackData, prefix="ap"):
    action: str  # done, no_show, cancel, day
    id: int = 0
    shift: int = 0


def day_kb(appointments, shift: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    sizes = []
    for a in appointments:
        if a["status"] != "planned":
            continue
        t = a["starts_at"][11:16]
        kb.button(text=f"{t} пришёл", callback_data=ApptCb(action="done", id=a["id"], shift=shift))
        kb.button(text="не пришёл", callback_data=ApptCb(action="no_show", id=a["id"], shift=shift))
        kb.button(text="отмена", callback_data=ApptCb(action="cancel", id=a["id"], shift=shift))
        sizes.append(3)
    kb.button(text="<", callback_data=ApptCb(action="day", shift=shift - 1))
    kb.button(text=">", callback_data=ApptCb(action="day", shift=shift + 1))
    sizes.append(2)
    kb.adjust(*sizes)
    return kb.as_markup()


class PayCb(CallbackData, prefix="pay"):
    action: str  # full, debt, other
    id: int  # id записи


def pay_kb(appointment_id: int, price: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=f"Оплатил {price} ₽", callback_data=PayCb(action="full", id=appointment_id))
    kb.button(text="Другая сумма", callback_data=PayCb(action="other", id=appointment_id))
    kb.button(text="В долг", callback_data=PayCb(action="debt", id=appointment_id))
    kb.adjust(1, 2)
    return kb.as_markup()


class ReportCb(CallbackData, prefix="rp"):
    action: str  # show, tax, xlsx
    kind: str = "month"
    rate: int = 0


def report_kb(kind: str, rate: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for k, title in (("week", "Неделя"), ("month", "Месяц"), ("prev_month", "Прошлый месяц")):
        mark = "· " if k == kind else ""
        kb.button(text=mark + title, callback_data=ReportCb(action="show", kind=k))
    other = 6 if rate == 4 else 4
    kb.button(text=f"Налог {other} % вместо {rate} %", callback_data=ReportCb(action="tax", kind=kind, rate=other))
    kb.button(text="Скачать Excel", callback_data=ReportCb(action="xlsx", kind=kind))
    kb.adjust(3, 1, 1)
    return kb.as_markup()
