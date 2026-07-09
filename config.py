"""Конфигурация приложения: загрузка переменных окружения."""

import os

from dotenv import load_dotenv

load_dotenv()

# API-ключ exchangerate.host читается из файла .env (переменная EXCHANGERATE_API_KEY).
EXCHANGERATE_API_KEY = os.getenv("EXCHANGERATE_API_KEY")
