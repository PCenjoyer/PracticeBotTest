"""Настройки пользователя: время напоминания, часовой пояс, вкл/выкл."""

import re
from zoneinfo import ZoneInfo

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from db import ensure_user, get_user, update_user_settings
from keyboards import settings_kb
from states import SettingsState

router = Router(name="settings")

TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def _settings_text(user: dict) -> str:
    enabled = bool(user["reminders_enabled"])
    return (
        "⚙️ *Настройки*\n\n"
        f"🕐 Время напоминания: *{user['reminder_time']}*\n"
        f"🌍 Часовой пояс: *{user['timezone']}*\n"
        f"🔔 Напоминания: *{'включены' if enabled else 'выключены'}*"
    )


@router.message(Command("settings"))
@router.message(F.text == "⚙️ Настройки")
async def cmd_settings(message: Message) -> None:
    await ensure_user(message.from_user.id, message.from_user.username)
    user = await get_user(message.from_user.id)
    await message.answer(
        _settings_text(user),
        reply_markup=settings_kb(bool(user["reminders_enabled"])),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "settings:toggle")
async def cb_toggle(query: CallbackQuery) -> None:
    user = await get_user(query.from_user.id)
    new_state = 0 if user["reminders_enabled"] else 1
    await update_user_settings(query.from_user.id, reminders_enabled=new_state)

    # пересоздаём cron-задачу
    from scheduler import reschedule_user
    await reschedule_user(query.from_user.id)

    user = await get_user(query.from_user.id)
    await query.message.edit_text(
        _settings_text(user),
        reply_markup=settings_kb(bool(user["reminders_enabled"])),
        parse_mode="Markdown",
    )
    await query.answer("Готово")


@router.callback_query(F.data == "settings:time")
async def cb_time(query: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(SettingsState.waiting_time)
    await query.message.answer(
        "Введи время напоминания в формате HH:MM (24 ч), например `09:30`.\n"
        "Отменить — /cancel",
        parse_mode="Markdown",
    )
    await query.answer()


@router.message(SettingsState.waiting_time)
async def set_time(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if not TIME_RE.match(text):
        await message.answer("Неверный формат. Введи как HH:MM, например 09:30.")
        return
    h, m = text.split(":")
    normalized = f"{int(h):02d}:{int(m):02d}"

    await update_user_settings(message.from_user.id, reminder_time=normalized)
    from scheduler import reschedule_user
    await reschedule_user(message.from_user.id)
    await state.clear()

    user = await get_user(message.from_user.id)
    await message.answer(
        f"✅ Время напоминания: *{normalized}*\n\n" + _settings_text(user),
        reply_markup=settings_kb(bool(user["reminders_enabled"])),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "settings:tz")
async def cb_tz(query: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(SettingsState.waiting_tz)
    await query.message.answer(
        "Введи часовой пояс IANA, например:\n"
        "`Europe/Moscow`, `Europe/Kiev`, `Asia/Almaty`, `Asia/Tashkent`, `UTC`.\n"
        "Отменить — /cancel",
        parse_mode="Markdown",
    )
    await query.answer()


@router.message(SettingsState.waiting_tz)
async def set_tz(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    try:
        ZoneInfo(text)
    except Exception:
        await message.answer(
            "Неизвестный часовой пояс. Примеры: Europe/Moscow, UTC, Asia/Almaty."
        )
        return

    await update_user_settings(message.from_user.id, timezone_str=text)
    from scheduler import reschedule_user
    await reschedule_user(message.from_user.id)
    await state.clear()

    user = await get_user(message.from_user.id)
    await message.answer(
        f"✅ Часовой пояс: *{text}*\n\n" + _settings_text(user),
        reply_markup=settings_kb(bool(user["reminders_enabled"])),
        parse_mode="Markdown",
    )
