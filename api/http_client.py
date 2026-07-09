import time

import requests

RETRY_DELAYS = (1, 2, 4)
MAX_RETRIES = len(RETRY_DELAYS)


def handle_response(response: requests.Response) -> tuple[bool, str]:
    """Проверяет HTTP-ответ и возвращает кортеж (успех, сообщение).

    Для успешного ответа возвращает (True, "Успешно"), иначе — (False, текст
    ошибки) с расшифровкой распространённых кодов состояния.
    """
    if response.ok:
        return True, "Успешно"

    basic_errors = {
        400: "Некорректный запрос.",
        401: "Требуется авторизация. Необходимо указать API ключ в переменной окружения EXCHANGERATE_API_KEY",
        403: "Доступ запрещен.",
        404: "Ресурс не найден.",
        429: "Слишком много запросов.",
        500: "Внутренняя ошибка сервера.",
        502: "Плохой шлюз.",
        503: "Сервис временно недоступен.",
        504: "Таймаут шлюза.",
    }

    reason = basic_errors.get(response.status_code, "Неизвестная ошибка.")
    return False, f"Ошибка {response.status_code}: {reason}"


def _get_json_error(response: requests.Response) -> str | None:
    """Извлекает текст ошибки из JSON-ответа API (поле success: false)."""
    try:
        data = response.json()
    except ValueError:
        return None

    if not isinstance(data, dict) or data.get("success") is not False:
        return None

    error = data.get("error", {})
    if isinstance(error, dict):
        return error.get("info", "Не удалось выполнить запрос.")
    return "Не удалось выполнить запрос."


def _should_retry_response(response: requests.Response) -> bool:
    """Определяет, нужно ли повторить запрос по коду ответа (429 — слишком
    много запросов).
    """
    return response.status_code == 429


def _should_retry_exception(error: requests.RequestException) -> bool:
    """Определяет, нужно ли повторить запрос при сетевой ошибке
    (обрыв соединения, таймаут, ошибка чанкованной передачи).
    """
    return isinstance(
        error,
        (requests.ConnectionError, requests.Timeout, requests.ChunkedEncodingError),
    )


def _request_with_retries(
    make_request,
    method_label: str,
) -> requests.Response | None:
    """Выполняет запрос с повторными попытками при ошибках 429 и временных
    сетевых сбоях, делая паузы из RETRY_DELAYS между попытками.

    Возвращает успешный ответ или None, если все попытки исчерпаны.
    """
    retry_reason = ""

    for attempt in range(MAX_RETRIES + 1):
        if attempt > 0:
            delay = RETRY_DELAYS[attempt - 1]
            print(f"{retry_reason} Повтор через {delay} с...")
            time.sleep(delay)

        try:
            response = make_request()
        except requests.RequestException as error:
            if _should_retry_exception(error) and attempt < MAX_RETRIES:
                retry_reason = f"Сетевая ошибка ({method_label}): {error}."
                continue
            print(f"Ошибка {method_label} запроса: {error}")
            return None

        if _should_retry_response(response):
            if attempt < MAX_RETRIES:
                retry_reason = "Ошибка 429: слишком много запросов."
                continue
            _, message = handle_response(response)
            print(message)
            return None

        is_success, message = handle_response(response)
        if not is_success:
            print(message)
            return None

        json_error = _get_json_error(response)
        if json_error:
            print(json_error)
            return None
        return response

    return None


def get_request(url: str, params=None, timeout=10) -> requests.Response | None:
    """Выполняет GET-запрос с повторными попытками и обработкой ошибок.

    Возвращает успешный ответ requests.Response или None при ошибке.
    """
    if not url:
        print("URL не должен быть пустым.")
        return None

    return _request_with_retries(
        lambda: requests.get(url, params=params, timeout=timeout),
        "GET",
    )


def post_request(
    url: str,
    body: dict | None = None,
    params: dict | None = None,
    headers: dict | None = None,
    timeout: int = 15,
) -> requests.Response | None:
    """Выполняет POST-запрос с повторными попытками и обработкой ошибок.

    Возвращает успешный ответ requests.Response или None при ошибке.
    """
    if not url:
        print("URL не должен быть пустым.")
        return None

    return _request_with_retries(
        lambda: requests.post(
            url,
            json=body if body is not None else {},
            params=params,
            headers=headers,
            timeout=timeout,
        ),
        "POST",
    )
