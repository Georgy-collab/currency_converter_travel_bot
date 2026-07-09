"""Inline-клавиатуры бота."""

from telebot import types

from bot.formatters import Trip


def main_menu() -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        types.InlineKeyboardButton("✈️  Новое путешествие", callback_data="menu:new_trip"),
    )
    keyboard.add(
        types.InlineKeyboardButton("🌍  Мои путешествия", callback_data="menu:trips"),
        types.InlineKeyboardButton("💰  Баланс", callback_data="menu:balance"),
    )
    keyboard.add(
        types.InlineKeyboardButton("📋  История", callback_data="menu:history"),
        types.InlineKeyboardButton("💱  Курс", callback_data="menu:set_rate"),
    )
    return keyboard


def back_to_menu() -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup()
    keyboard.add(
        types.InlineKeyboardButton("🏠  Главное меню", callback_data="menu:main"),
    )
    return keyboard


def rate_confirm_keyboard() -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        types.InlineKeyboardButton("👍  Подходит", callback_data="rate:yes"),
        types.InlineKeyboardButton("✏️  Свой курс", callback_data="rate:no"),
    )
    return keyboard


def expense_confirm_keyboard(expense_id: str) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        types.InlineKeyboardButton("✅  Учесть", callback_data=f"expense:yes:{expense_id}"),
        types.InlineKeyboardButton("↩️  Отмена", callback_data="expense:no"),
    )
    return keyboard


def trips_keyboard(trips: list[Trip], active_trip_id: int | None) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    for trip in trips:
        icon = "📍" if trip.id == active_trip_id else "🗺️"
        keyboard.add(
            types.InlineKeyboardButton(
                f"{icon}  {trip.title}",
                callback_data=f"trip:switch:{trip.id}",
            )
        )
    keyboard.add(
        types.InlineKeyboardButton("🏠  Главное меню", callback_data="menu:main"),
    )
    return keyboard
