"""Обработчики сообщений и callback-кнопок Telegram-бота."""

import uuid

import telebot
from telebot import types

from api.exchangrate import convert_currency, get_exchange_rate, resolve_trip_currencies
from bot import database as db
from bot import states
from bot.formatters import format_balance, format_conversion, format_expense_line, format_rate
from bot.keyboards import (
    back_to_menu,
    expense_confirm_keyboard,
    main_menu,
    rate_confirm_keyboard,
    trips_keyboard,
)

WELCOME_TEXT = (
    "👋  Привет! Я — кошелёк путешественника.\n\n"
    "Помогу вести бюджет в поездке: конвертирую расходы и покажу остаток "
    "в валюте страны пребывания и домашней валюте.\n\n"
    "✈️  Начните с создания путешествия или выберите раздел в меню."
)


def register_handlers(bot: telebot.TeleBot) -> None:
    @bot.message_handler(commands=["start"])
    def handle_start(message: types.Message) -> None:
        user_id = message.from_user.id
        db.ensure_user(user_id)
        db.clear_session(user_id)
        bot.send_message(message.chat.id, WELCOME_TEXT, reply_markup=main_menu())

    @bot.message_handler(commands=["newtrip"])
    def handle_newtrip_command(message: types.Message) -> None:
        start_new_trip(bot, message)

    @bot.message_handler(commands=["switch"])
    def handle_switch_command(message: types.Message) -> None:
        show_trips(bot, message)

    @bot.message_handler(commands=["balance"])
    def handle_balance_command(message: types.Message) -> None:
        show_balance(bot, message)

    @bot.message_handler(commands=["history"])
    def handle_history_command(message: types.Message) -> None:
        show_history(bot, message)

    @bot.message_handler(commands=["setrate"])
    def handle_setrate_command(message: types.Message) -> None:
        start_set_rate(bot, message)

    @bot.callback_query_handler(func=lambda call: call.data.startswith("menu:"))
    def handle_menu(call: types.CallbackQuery) -> None:
        bot.answer_callback_query(call.id)
        action = call.data.split(":", 1)[1]
        message = call.message

        if action == "main":
            bot.edit_message_text(
                WELCOME_TEXT,
                message.chat.id,
                message.message_id,
                reply_markup=main_menu(),
            )
            return
        if action == "new_trip":
            start_new_trip(bot, message, edit=True, user_id=call.from_user.id)
            return
        if action == "trips":
            show_trips(bot, message, edit=True, user_id=call.from_user.id)
            return
        if action == "balance":
            show_balance(bot, message, edit=True, user_id=call.from_user.id)
            return
        if action == "history":
            show_history(bot, message, edit=True, user_id=call.from_user.id)
            return
        if action == "set_rate":
            start_set_rate(bot, message, edit=True, user_id=call.from_user.id)

    @bot.callback_query_handler(func=lambda call: call.data.startswith("trip:switch:"))
    def handle_trip_switch(call: types.CallbackQuery) -> None:
        bot.answer_callback_query(call.id, "Путешествие выбрано")
        user_id = call.from_user.id
        trip_id = int(call.data.split(":")[2])
        trip = db.get_trip(trip_id, user_id)
        if trip is None:
            bot.send_message(call.message.chat.id, "Путешествие не найдено.")
            return
        db.set_active_trip(user_id, trip_id)
        bot.edit_message_text(
            f"📍  Активное путешествие: {trip.title}\n\n{format_balance(trip)}",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=back_to_menu(),
        )

    @bot.callback_query_handler(func=lambda call: call.data.startswith("rate:"))
    def handle_rate_confirm(call: types.CallbackQuery) -> None:
        bot.answer_callback_query(call.id)
        user_id = call.from_user.id
        state, payload = db.get_session(user_id)
        if state != states.TRIP_RATE_CONFIRM:
            return

        if call.data == "rate:no":
            db.set_session(user_id, states.TRIP_CUSTOM_RATE, payload)
            bot.send_message(
                call.message.chat.id,
                f"✏️  Введите свой курс: сколько {payload['dest_currency']} за 1 "
                f"{payload['home_currency']}.\n"
                f"Например: 0.09",
            )
            return

        db.set_session(user_id, states.TRIP_INITIAL_AMOUNT, payload)
        bot.send_message(
            call.message.chat.id,
            f"💰  Введите начальную сумму в {payload['home_currency']} "
            f"(домашняя валюта):",
        )

    @bot.callback_query_handler(func=lambda call: call.data.startswith("expense:"))
    def handle_expense_confirm(call: types.CallbackQuery) -> None:
        user_id = call.from_user.id
        state, payload = db.get_session(user_id)
        if state != states.PENDING_EXPENSE:
            bot.answer_callback_query(call.id)
            return

        if call.data == "expense:no":
            db.clear_session(user_id)
            bot.answer_callback_query(call.id, "Расход не учтён")
            bot.send_message(
                call.message.chat.id,
                "↩️  Расход не учтён.",
                reply_markup=main_menu(),
            )
            return

        expense_id = call.data.split(":", 2)[2]
        if payload.get("expense_id") != expense_id:
            bot.answer_callback_query(call.id)
            return

        trip = db.get_active_trip(user_id)
        if trip is None:
            db.clear_session(user_id)
            bot.answer_callback_query(call.id)
            bot.send_message(call.message.chat.id, "Активное путешествие не найдено.")
            return

        db.apply_expense(
            trip.id,
            user_id,
            payload["amount_dest"],
            payload["amount_home"],
        )
        db.clear_session(user_id)
        updated_trip = db.get_active_trip(user_id)
        bot.answer_callback_query(call.id, "Расход учтён")
        bot.send_message(
            call.message.chat.id,
            "✅  Расход учтён.\n\n" + format_balance(updated_trip),
            reply_markup=main_menu(),
        )

    @bot.message_handler(func=lambda message: True, content_types=["text"])
    def handle_text(message: types.Message) -> None:
        user_id = message.from_user.id
        db.ensure_user(user_id)
        text = message.text.strip()
        state, payload = db.get_session(user_id)

        if state == states.TRIP_HOME_COUNTRY:
            handle_trip_home_country(bot, message, text)
            return
        if state == states.TRIP_DEST_COUNTRY:
            handle_trip_dest_country(bot, message, text, payload)
            return
        if state == states.TRIP_CUSTOM_RATE:
            handle_custom_rate(bot, message, text, payload)
            return
        if state == states.TRIP_INITIAL_AMOUNT:
            handle_initial_amount(bot, message, text, payload)
            return
        if state == states.SET_RATE:
            handle_set_rate_value(bot, message, text)
            return
        if state == states.PENDING_EXPENSE:
            bot.send_message(
                message.chat.id,
                "Сначала ответьте на вопрос об учёте расхода кнопками ниже.",
            )
            return

        if _is_number(text):
            handle_expense_amount(bot, message, text)
            return

        bot.send_message(
            message.chat.id,
            "Не понял сообщение. Используйте меню или отправьте число как сумму расхода.",
            reply_markup=main_menu(),
        )


def start_new_trip(
    bot: telebot.TeleBot,
    message: types.Message,
    edit: bool = False,
    user_id: int | None = None,
) -> None:
    uid = user_id or message.from_user.id
    db.ensure_user(uid)
    db.set_session(uid, states.TRIP_HOME_COUNTRY, {})
    text = "🌍  Введите страну отправления (откуда выезжаете):"
    if edit:
        bot.edit_message_text(text, message.chat.id, message.message_id)
    else:
        bot.send_message(message.chat.id, text)


def show_trips(
    bot: telebot.TeleBot,
    message: types.Message,
    edit: bool = False,
    user_id: int | None = None,
) -> None:
    uid = user_id or message.from_user.id
    trips = db.list_trips(uid)
    active_trip = db.get_active_trip(uid)
    if not trips:
        text = "🗺️  У вас пока нет путешествий.\nСоздайте первое!"
        markup = main_menu()
    else:
        text = "🌍  Выберите путешествие:"
        markup = trips_keyboard(trips, active_trip.id if active_trip else None)

    if edit:
        bot.edit_message_text(text, message.chat.id, message.message_id, reply_markup=markup)
    else:
        bot.send_message(message.chat.id, text, reply_markup=markup)


def show_balance(
    bot: telebot.TeleBot,
    message: types.Message,
    edit: bool = False,
    user_id: int | None = None,
) -> None:
    uid = user_id or message.from_user.id
    trip = db.get_active_trip(uid)
    if trip is None:
        text = "💰  Нет активного путешествия.\nСоздайте или выберите его в «Мои путешествия»."
        markup = main_menu()
    else:
        text = f"💼  {trip.title}\n\n{format_balance(trip)}"
        markup = back_to_menu()

    if edit:
        bot.edit_message_text(text, message.chat.id, message.message_id, reply_markup=markup)
    else:
        bot.send_message(message.chat.id, text, reply_markup=markup)


def show_history(
    bot: telebot.TeleBot,
    message: types.Message,
    edit: bool = False,
    user_id: int | None = None,
) -> None:
    uid = user_id or message.from_user.id
    trip = db.get_active_trip(uid)
    if trip is None:
        text = "📋  Нет активного путешествия."
        markup = main_menu()
    else:
        expenses = db.list_expenses(trip.id, uid)
        if not expenses:
            text = f"📋  История расходов ({trip.title}) пуста."
        else:
            lines = [
                format_expense_line(item, trip.dest_currency, trip.home_currency)
                for item in expenses
            ]
            text = f"📋  История расходов ({trip.title}):\n\n" + "\n".join(lines)
        markup = back_to_menu()

    if edit:
        bot.edit_message_text(text, message.chat.id, message.message_id, reply_markup=markup)
    else:
        bot.send_message(message.chat.id, text, reply_markup=markup)


def start_set_rate(
    bot: telebot.TeleBot,
    message: types.Message,
    edit: bool = False,
    user_id: int | None = None,
) -> None:
    uid = user_id or message.from_user.id
    trip = db.get_active_trip(uid)
    if trip is None:
        text = "💱  Сначала выберите или создайте путешествие."
        markup = main_menu()
        if edit:
            bot.edit_message_text(text, message.chat.id, message.message_id, reply_markup=markup)
        else:
            bot.send_message(message.chat.id, text, reply_markup=markup)
        return

    db.set_session(uid, states.SET_RATE, {"trip_id": trip.id})
    text = (
        f"💱  Текущий курс: {format_rate(trip.rate, trip.home_currency, trip.dest_currency)}\n\n"
        f"Введите новый курс: сколько {trip.dest_currency} за 1 {trip.home_currency}."
    )
    if edit:
        bot.edit_message_text(text, message.chat.id, message.message_id)
    else:
        bot.send_message(message.chat.id, text)


def handle_trip_home_country(bot: telebot.TeleBot, message: types.Message, country: str) -> None:
    if not country:
        bot.send_message(message.chat.id, "Введите название страны.")
        return
    db.set_session(message.from_user.id, states.TRIP_DEST_COUNTRY, {"home_country": country})
    bot.send_message(message.chat.id, "🎯  Введите страну назначения:")


def handle_trip_dest_country(
    bot: telebot.TeleBot,
    message: types.Message,
    country: str,
    payload: dict,
) -> None:
    if not country:
        bot.send_message(message.chat.id, "Введите название страны.")
        return

    home_country = payload["home_country"]
    bot.send_message(message.chat.id, "⏳  Проверяю валюты и курс...")

    home_currency, dest_currency, error = resolve_trip_currencies(home_country, country)
    if error:
        bot.send_message(message.chat.id, error, reply_markup=main_menu())
        db.clear_session(message.from_user.id)
        return

    rate = get_exchange_rate(home_currency, dest_currency)
    if rate is None:
        bot.send_message(
            message.chat.id,
            "Не удалось получить курс от API. Попробуйте позже.",
            reply_markup=main_menu(),
        )
        db.clear_session(message.from_user.id)
        return

    draft = {
        "home_country": home_country,
        "dest_country": country,
        "home_currency": home_currency,
        "dest_currency": dest_currency,
        "rate": rate,
        "title": country.strip().title(),
    }
    db.set_session(message.from_user.id, states.TRIP_RATE_CONFIRM, draft)
    bot.send_message(
        message.chat.id,
        f"💱  Валюты: {home_currency} → {dest_currency}\n"
        f"Текущий курс: {format_rate(rate, home_currency, dest_currency)}\n\n"
        "Подходит этот курс?",
        reply_markup=rate_confirm_keyboard(),
    )


def handle_custom_rate(
    bot: telebot.TeleBot,
    message: types.Message,
    text: str,
    payload: dict,
) -> None:
    rate = _parse_positive_number(text)
    if rate is None:
        bot.send_message(message.chat.id, "Введите положительное число — курс обмена.")
        return

    payload["rate"] = rate
    payload["manual_rate"] = True
    db.set_session(message.from_user.id, states.TRIP_INITIAL_AMOUNT, payload)
    bot.send_message(
        message.chat.id,
        f"✅  Курс сохранён: {format_rate(rate, payload['home_currency'], payload['dest_currency'])}\n\n"
        f"💰  Введите начальную сумму в {payload['home_currency']}:",
    )


def handle_initial_amount(
    bot: telebot.TeleBot,
    message: types.Message,
    text: str,
    payload: dict,
) -> None:
    amount_home = _parse_positive_number(text)
    if amount_home is None:
        bot.send_message(message.chat.id, "Введите положительное число — сумму в домашней валюте.")
        return

    home_currency = payload["home_currency"]
    dest_currency = payload["dest_currency"]

    if payload.get("manual_rate"):
        rate = payload["rate"]
        amount_dest = amount_home * rate
    else:
        conversion = convert_currency(home_currency, dest_currency, amount_home)
        if conversion is None:
            bot.send_message(
                message.chat.id,
                "Не удалось конвертировать сумму через API. Попробуйте позже.",
            )
            return
        amount_dest = float(conversion["result"])
        rate = float(conversion["info"]["quote"])

    user_id = message.from_user.id
    trip = db.create_trip(
        user_id=user_id,
        title=payload["title"],
        home_country=payload["home_country"],
        dest_country=payload["dest_country"],
        home_currency=home_currency,
        dest_currency=dest_currency,
        rate=rate,
        balance_home=amount_home,
        balance_dest=amount_dest,
    )
    db.clear_session(user_id)
    bot.send_message(
        message.chat.id,
        f"🎉  Путешествие «{trip.title}» создано!\n\n"
        f"Стартовый баланс:\n"
        f"{format_conversion(amount_dest, dest_currency, amount_home, home_currency)}\n\n"
        f"{format_balance(trip)}\n\n"
        "Отправляйте числа как расходы в валюте страны пребывания.",
        reply_markup=main_menu(),
    )


def handle_set_rate_value(bot: telebot.TeleBot, message: types.Message, text: str) -> None:
    rate = _parse_positive_number(text)
    if rate is None:
        bot.send_message(message.chat.id, "Введите положительное число — новый курс.")
        return

    user_id = message.from_user.id
    _, payload = db.get_session(user_id)
    trip_id = payload.get("trip_id")
    trip = db.get_trip(trip_id, user_id) if trip_id else db.get_active_trip(user_id)
    if trip is None:
        db.clear_session(user_id)
        bot.send_message(message.chat.id, "Путешествие не найдено.", reply_markup=main_menu())
        return

    db.update_trip_rate(trip.id, user_id, rate)
    db.clear_session(user_id)
    updated_trip = db.get_trip(trip.id, user_id)
    bot.send_message(
        message.chat.id,
        f"✅  Курс обновлён: {format_rate(rate, trip.home_currency, trip.dest_currency)}\n\n"
        f"{format_balance(updated_trip)}",
        reply_markup=main_menu(),
    )


def handle_expense_amount(bot: telebot.TeleBot, message: types.Message, text: str) -> None:
    user_id = message.from_user.id
    trip = db.get_active_trip(user_id)
    if trip is None:
        bot.send_message(
            message.chat.id,
            "Сначала создайте или выберите путешествие.",
            reply_markup=main_menu(),
        )
        return

    amount_dest = _parse_positive_number(text)
    if amount_dest is None:
        bot.send_message(message.chat.id, "Отправьте число — сумму расхода.")
        return

    conversion = convert_currency(trip.dest_currency, trip.home_currency, amount_dest)
    if conversion is None:
        bot.send_message(
            message.chat.id,
            "Не удалось конвертировать расход. Попробуйте позже.",
        )
        return

    amount_home = float(conversion["result"])
    expense_id = uuid.uuid4().hex[:8]
    db.set_session(
        user_id,
        states.PENDING_EXPENSE,
        {
            "expense_id": expense_id,
            "amount_dest": amount_dest,
            "amount_home": amount_home,
        },
    )
    bot.send_message(
        message.chat.id,
        f"💸  {format_conversion(amount_dest, trip.dest_currency, amount_home, trip.home_currency)}\n\n"
        "Учесть как расход?",
        reply_markup=expense_confirm_keyboard(expense_id),
    )


def _is_number(text: str) -> bool:
    return _parse_positive_number(text) is not None


def _parse_positive_number(text: str) -> float | None:
    normalized = text.replace(",", ".").replace(" ", "")
    try:
        value = float(normalized)
    except ValueError:
        return None
    if value <= 0:
        return None
    return value
