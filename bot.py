"""Точка входа: запуск aiogram и планировщика напоминаний."""

import asyncio
import logging
import os
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from db import init_db
from handlers import cards, common, decks
from handlers import settings as settings_handler
from handlers import stats, train
from scheduler import setup_scheduler


def _load_env() -> None:
    """Мини-загрузчик .env, без зависимости от python-dotenv."""
    env_path = Path(__file__).parent / ".env"
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    )
    _load_env()

    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise SystemExit(
            "BOT_TOKEN не задан. Создай .env по примеру .env.example "
            "и впиши токен от @BotFather."
        )

    await init_db()

    bot = Bot(token=token)
    dp = Dispatcher(storage=MemoryStorage())

    dp.include_router(common.router)
    dp.include_router(decks.router)
    dp.include_router(cards.router)
    dp.include_router(train.router)
    dp.include_router(stats.router)
    dp.include_router(settings_handler.router)

    await setup_scheduler(bot)
    await bot.delete_webhook(drop_pending_updates=True)

    logging.info("Bot is running. Press Ctrl+C to stop.")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
