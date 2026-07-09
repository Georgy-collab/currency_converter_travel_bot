# Currency Converter Travel Bot

Telegram-бот — мини-кошелёк для путешественника с конвертацией валют через [exchangerate.host](https://exchangerate.host/).

## Возможности

- Создание путешествий с валютной парой (страна отправления → страна назначения)
- Получение курса через API и возможность задать свой (например, по обменнику)
- Стартовый баланс в домашней и местной валюте
- Учёт расходов: отправьте число — бот конвертирует и предложит записать трату
- Несколько путешествий с переключением между ними
- Inline-меню и команды `/newtrip`, `/switch`, `/balance`, `/history`, `/setrate`
- Локальное хранение данных в SQLite

## Структура проекта

```
api/
  http_client.py   — HTTP-запросы с повторами и обработкой ошибок
  exchangrate.py   — работа с exchangerate.host (/convert, /live, /list)
  countries.py     — сопоставление стран и валют

bot/
  main.py          — точка входа бота
  handlers.py      — обработчики сообщений и кнопок
  database.py      — SQLite (wallet.db)
  keyboards.py     — inline-клавиатуры
  states.py        — состояния диалога
  formatters.py    — форматирование сумм и текстов

config.py          — загрузка переменных окружения
run_bot.py         — запуск бота
env.example.txt    — шаблон .env
```

## Установка

1. Клонируйте репозиторий и перейдите в папку проекта.

2. Создайте виртуальное окружение и установите зависимости:

```bash
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

3. Скопируйте `env.example.txt` в `.env` и заполните переменные:

```env
EXCHANGERATE_API_KEY=ваш_ключ_exchangerate
TELEGRAM_BOT_TOKEN=токен_от_BotFather
```

## Запуск

```bash
python run_bot.py
```

## Использование API отдельно

```python
from api.exchangrate import convert_currency, get_exchange_rate, get_live_rates

# Конвертация суммы
result = convert_currency("USD", "EUR", 100)
if result:
    print(result["result"])

# Курс: сколько EUR за 1 USD
rate = get_exchange_rate("USD", "EUR")

# Актуальные курсы
rates = get_live_rates("USD", ["EUR", "GBP", "RUB"])
```

Все запросы к API идут через `api/http_client.py`. Ошибки HTTP и JSON (`success: false`) выводятся в консоль.

## База данных

Файл `wallet.db` создаётся автоматически при первом запуске бота. Добавлен в `.gitignore`.

## Репозиторий

https://github.com/Georgy-collab/currency_converter_travel_bot
