"""Форматирование чисел и текстов для сообщений бота."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Trip:
    id: int
    user_id: int
    title: str
    home_country: str
    dest_country: str
    home_currency: str
    dest_currency: str
    rate: float
    balance_home: float
    balance_dest: float
    created_at: str


@dataclass
class Expense:
    id: int
    trip_id: int
    amount_dest: float
    amount_home: float
    created_at: str


def format_amount(value: float) -> str:
    rounded = round(value, 2)
    if rounded == int(rounded):
        text = f"{int(rounded):,}".replace(",", " ")
    else:
        text = f"{rounded:,.2f}".replace(",", " ")
    return text


def format_rate(rate: float, home_currency: str, dest_currency: str) -> str:
    return (
        f"1 {home_currency} = {format_amount(rate)} {dest_currency}"
    )


def format_balance(trip: Trip) -> str:
    return (
        f"Остаток: {format_amount(trip.balance_dest)} {trip.dest_currency} = "
        f"{format_amount(trip.balance_home)} {trip.home_currency}"
    )


def format_conversion(
    amount_dest: float,
    dest_currency: str,
    amount_home: float,
    home_currency: str,
) -> str:
    return (
        f"{format_amount(amount_dest)} {dest_currency} = "
        f"{format_amount(amount_home)} {home_currency}"
    )


def format_expense_line(expense: Expense, dest_currency: str, home_currency: str) -> str:
    when = datetime.fromisoformat(expense.created_at).strftime("%d.%m.%Y %H:%M")
    return (
        f"• {when}: {format_conversion(expense.amount_dest, dest_currency, expense.amount_home, home_currency)}"
    )
