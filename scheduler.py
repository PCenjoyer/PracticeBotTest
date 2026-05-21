"""
Планировщик напоминаний (APScheduler).

Каждому пользователю заводится cron-задача, которая по его локальному времени
проверяет количество карточек к повторению и шлёт уведомление.
"""

from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from db import count_due_for_user, get_all_users, get_user

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None
_bot: Bot | None = None


def _get_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler()
    return _scheduler


async def setup_scheduler(bot: Bot) -> None:
    """Поднять планировщик и зарегистрировать задачи для всех пользователей."""
    global _bot
    _bot = bot
    sched = _get_scheduler()
    users = await get_all_users()
    for user in users:
        _schedule_user_job(user)
    sched.start()
    logger.info("Scheduler started with %d users", len(users))


def _job_id(user_id: int) -> str:
    return f"reminder_{user_id}"


def _schedule_user_job(user: dict) -> None:
    sched = _get_scheduler()
    job_id = _job_id(user["user_id"])
    if sched.get_job(job_id):
        sched.remove_job(job_id)
    if not user["reminders_enabled"]:
        return
    try:
        tz = ZoneInfo(user["timezone"])
    except Exception:
        tz = ZoneInfo("UTC")
    hour, minute = user["reminder_time"].split(":")
    sched.add_job(
        send_reminder,
        CronTrigger(hour=int(hour), minute=int(minute), timezone=tz),
        id=job_id,
        args=[user["user_id"]],
        replace_existing=True,
    )


async def reschedule_user(user_id: int) -> None:
    user = await get_user(user_id)
    if user:
        _schedule_user_job(user)


async def send_reminder(user_id: int) -> None:
    if _bot is None:
        return
    try:
        due = await count_due_for_user(user_id)
        if due <= 0:
            return
        try:
            await _bot.send_message(
                user_id,
                f"📚 У тебя {due} карточек к повторению! Время потренироваться — /train",
            )
        except Exception as e:
            logger.warning("Failed to send reminder to %s: %s", user_id, e)
    except Exception as e:
        logger.exception("Reminder job error for user %s: %s", user_id, e)
