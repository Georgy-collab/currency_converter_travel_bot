"""Доступ к exchangerate.host API.

Все функции возвращают данные (словарь или число) либо None при ошибке.
Вывод сообщений об ошибках остаётся на стороне http_client.
"""

from config import EXCHANGERATE_API_KEY
from api.countries import resolve_country_currency
from api.http_client import get_request

LIVE_RATES_URL = "http://api.exchangerate.host/live"
CONVERT_URL = "http://api.exchangerate.host/convert"
ALL_CURRENCIES_URL = "http://api.exchangerate.host/list"


def get_live_rates(source: str = "USD", currencies: list[str] | None = None) -> dict | None:
    """Запрашивает актуальные курсы относительно базовой валюты source.

    Параметр currencies — список кодов целевых валют (например, ["EUR", "GBP"]).
    Возвращает словарь ответа API или None при ошибке запроса.
    """
    base = source.strip().upper()
    if not base:
        return None

    params = {
        "access_key": EXCHANGERATE_API_KEY,
        "source": base,
    }
    if currencies:
        params["currencies"] = ",".join(
            code.strip().upper() for code in currencies if code.strip()
        )

    response = get_request(LIVE_RATES_URL, params=params)
    if response is None:
        return None
    return response.json()


def convert_currency(from_currency: str, to_currency: str, amount: float) -> dict | None:
    """Конвертирует сумму из одной валюты в другую через /convert API.

    Например, convert_currency("USD", "EUR", 100) — сколько EUR в 100 USD.
    Возвращает словарь ответа API или None при ошибке запроса.
    """
    source = from_currency.strip().upper()
    target = to_currency.strip().upper()
    if not source or not target or amount < 0:
        return None

    params = {
        "access_key": EXCHANGERATE_API_KEY,
        "from": source,
        "to": target,
        "amount": amount,
    }

    response = get_request(CONVERT_URL, params=params)
    if response is None:
        return None
    return response.json()


def get_exchange_rate(from_currency: str, to_currency: str) -> float | None:
    """Возвращает курс: сколько to_currency за 1 from_currency."""
    data = convert_currency(from_currency, to_currency, 1)
    if data is None:
        return None
    return float(data["info"]["quote"])


def get_all_supported_currencies() -> dict | None:
    """Возвращает список поддерживаемых валют API."""
    params = {
        "access_key": EXCHANGERATE_API_KEY,
    }
    response = get_request(ALL_CURRENCIES_URL, params=params)
    if response is None:
        return None
    return response.json()


def resolve_trip_currencies(
    home_country: str,
    dest_country: str,
) -> tuple[str | None, str | None, str | None]:
    """Определяет валюты по странам и проверяет пару через API.

    Возвращает (home_currency, dest_currency, error_message).
    """
    home_currency = resolve_country_currency(home_country)
    if home_currency is None:
        return None, None, (
            f"Не удалось определить валюту для страны «{home_country}». "
            "Попробуйте другое название."
        )

    dest_currency = resolve_country_currency(dest_country)
    if dest_currency is None:
        return None, None, (
            f"Не удалось определить валюту для страны «{dest_country}». "
            "Попробуйте другое название."
        )

    if home_currency == dest_currency:
        return None, None, "Страна отправления и назначения не должны совпадать."

    rate = get_exchange_rate(home_currency, dest_currency)
    if rate is None:
        return None, None, (
            f"Не удалось получить курс {home_currency} → {dest_currency}. "
            "Проверьте коды валют или попробуйте позже."
        )

    return home_currency, dest_currency, None

