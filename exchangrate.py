"""Доступ к exchangerate.host API.

Все функции возвращают данные (словарь или число) либо None при ошибке.
Вывод сообщений об ошибках остаётся на стороне вызывающего кода (CLI).
"""

from config import EXCHANGERATE_API_KEY
from http_client import get_request

LIVE_RATES_URL = "https://api.exchangerate.host/live"
CONVERT_URL = "https://api.exchangerate.host/convert"
ALL_CURRENCIES_URL = "https://api.exchangerate.host/list"


def get_live_rates(source: str = "USD", currencies: list[str] = ["EUR", "GBP"]) -> dict | None:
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
        "currencies": ",".join(
            code.strip().upper() for code in currencies if code.strip()
        ),
    }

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

def get_all_supported_currencies() -> list[str] | None:
    params = {
        "access_key": EXCHANGERATE_API_KEY,
    }
    response = get_request(ALL_CURRENCIES_URL, params=params)
    if response is None:
        return None
    return response.json()

if __name__ == "__main__":
    #data = get_live_rates()
    #print(data)
    #print(convert_currency("USD", "EUR", 100))
    print(get_all_supported_currencies())
