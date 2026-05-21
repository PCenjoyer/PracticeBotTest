"""Все клавиатуры бота (Reply + Inline)."""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)


def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📚 Мои колоды"), KeyboardButton(text="➕ Добавить карточку")],
            [KeyboardButton(text="🎯 Тренировка"), KeyboardButton(text="📊 Статистика")],
            [KeyboardButton(text="⚙️ Настройки"), KeyboardButton(text="ℹ️ Помощь")],
        ],
        resize_keyboard=True,
    )


def decks_kb(decks: list[dict], action: str = "view") -> InlineKeyboardMarkup:
    """
    Список колод. action кодируется в callback_data:
      deck:<action>:<deck_id>
    action: view | add | train
    """
    rows: list[list[InlineKeyboardButton]] = []
    for d in decks:
        label = f"{d['name']} · {d.get('card_count', 0)}"
        rows.append([InlineKeyboardButton(
            text=label,
            callback_data=f"deck:{action}:{d['deck_id']}",
        )])
    if action == "view":
        rows.append([InlineKeyboardButton(text="➕ Новая колода", callback_data="deck:new")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def deck_actions_kb(deck_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎯 Тренировать", callback_data=f"deck:train:{deck_id}")],
        [InlineKeyboardButton(text="➕ Добавить карточку", callback_data=f"deck:add:{deck_id}")],
        [InlineKeyboardButton(text="📋 Список карточек", callback_data=f"deck:list:{deck_id}")],
        [InlineKeyboardButton(text="🗑 Удалить колоду", callback_data=f"deck:delete:{deck_id}")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="deck:back")],
    ])


def deck_delete_confirm_kb(deck_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"deck:delete_yes:{deck_id}"),
            InlineKeyboardButton(text="❌ Отмена",      callback_data=f"deck:view:{deck_id}"),
        ],
    ])


def show_answer_kb(card_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👁 Показать ответ", callback_data=f"train:show:{card_id}")],
        [InlineKeyboardButton(text="🛑 Закончить",      callback_data="train:stop")],
    ])


def rate_kb(card_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🤯 Не помню", callback_data=f"train:rate:{card_id}:again"),
            InlineKeyboardButton(text="😓 Сложно",   callback_data=f"train:rate:{card_id}:hard"),
        ],
        [
            InlineKeyboardButton(text="🙂 Хорошо",   callback_data=f"train:rate:{card_id}:good"),
            InlineKeyboardButton(text="😎 Легко",    callback_data=f"train:rate:{card_id}:easy"),
        ],
        [InlineKeyboardButton(text="🛑 Закончить", callback_data="train:stop")],
    ])


def settings_kb(reminders_enabled: bool) -> InlineKeyboardMarkup:
    toggle_text = "🔔 Напоминания: ВКЛ" if reminders_enabled else "🔕 Напоминания: ВЫКЛ"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=toggle_text,           callback_data="settings:toggle")],
        [InlineKeyboardButton(text="⏰ Время напоминания", callback_data="settings:time")],
        [InlineKeyboardButton(text="🌍 Часовой пояс",     callback_data="settings:tz")],
    ])
