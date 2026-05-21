"""Стартовые команды: /start, /help, главное меню."""

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from db import ensure_user
from keyboards import main_menu_kb

router = Router(name="common")

HELP_TEXT = (
    "📚 *Бот-наставник для запоминания*\n\n"
    "Я помогу учить что угодно по алгоритму интервального повторения (SM-2). "
    "Чем лучше ты помнишь карточку — тем реже она появляется. "
    "Чем хуже — тем чаще.\n\n"
    "*Команды:*\n"
    "/start — главное меню\n"
    "/decks — мои колоды\n"
    "/newdeck — создать колоду\n"
    "/addcard — добавить карточку\n"
    "/train — начать тренировку\n"
    "/stats — статистика и прогресс\n"
    "/settings — настройки напоминаний\n"
    "/cancel — отменить текущее действие\n"
    "/help — справка\n\n"
    "*Как оценивать ответы:*\n"
    "🤯 Не помню — карточка скоро вернётся\n"
    "😓 Сложно — короткий интервал\n"
    "🙂 Хорошо — обычный интервал\n"
    "😎 Легко — длинный интервал"
)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await ensure_user(message.from_user.id, message.from_user.username)
    await message.answer(
        f"Привет, {message.from_user.first_name}! 👋\n\n" + HELP_TEXT,
        reply_markup=main_menu_kb(),
        parse_mode="Markdown",
    )


@router.message(Command("help"))
@router.message(F.text == "ℹ️ Помощь")
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT, reply_markup=main_menu_kb(), parse_mode="Markdown")


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state) -> None:
    await state.clear()
    await message.answer("Отменено.", reply_markup=main_menu_kb())
