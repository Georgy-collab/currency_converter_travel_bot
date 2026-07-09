"""Точка входа Telegram-бота."""

import sys
from pathlib import Path

import telebot

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config import TELEGRAM_BOT_TOKEN
from bot.database import init_db
from bot.handlers import register_handlers


def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("Не задан TELEGRAM_BOT_TOKEN в файле .env")

    init_db()
    bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN, parse_mode=None)
    register_handlers(bot)
    print("Бот запущен...")
    bot.infinity_polling()


if __name__ == "__main__":
    main()
