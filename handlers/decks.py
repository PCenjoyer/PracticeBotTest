"""Управление колодами: список, создание, удаление, просмотр карточек."""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from db import (
    create_deck,
    delete_deck,
    ensure_user,
    get_cards_by_deck,
    get_deck,
    get_user_decks,
)
from keyboards import deck_actions_kb, deck_delete_confirm_kb, decks_kb
from states import NewDeck

router = Router(name="decks")


@router.message(Command("decks"))
@router.message(F.text == "📚 Мои колоды")
async def cmd_decks(message: Message) -> None:
    await ensure_user(message.from_user.id, message.from_user.username)
    decks = await get_user_decks(message.from_user.id)
    if not decks:
        await message.answer(
            "У тебя пока нет колод. Создай первую — нажми кнопку ниже.",
            reply_markup=decks_kb([], action="view"),
        )
        return
    await message.answer("Твои колоды:", reply_markup=decks_kb(decks))


@router.message(Command("newdeck"))
async def cmd_newdeck(message: Message, state: FSMContext) -> None:
    await state.set_state(NewDeck.waiting_name)
    await message.answer("Как назовём новую колоду? Введи название.")


@router.callback_query(F.data == "deck:new")
async def cb_new_deck(query: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(NewDeck.waiting_name)
    await query.message.answer("Как назовём новую колоду? Введи название.")
    await query.answer()


@router.message(NewDeck.waiting_name)
async def deck_name_received(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if not name or len(name) > 100:
        await message.answer("Название должно быть от 1 до 100 символов. Попробуй ещё раз.")
        return
    await create_deck(message.from_user.id, name)
    await state.clear()
    await message.answer(f"✅ Колода «{name}» создана!")
    decks = await get_user_decks(message.from_user.id)
    await message.answer("Твои колоды:", reply_markup=decks_kb(decks))


@router.callback_query(F.data.startswith("deck:view:"))
async def cb_view_deck(query: CallbackQuery) -> None:
    deck_id = int(query.data.split(":")[2])
    deck = await get_deck(deck_id)
    if not deck or deck["user_id"] != query.from_user.id:
        await query.answer("Колода не найдена", show_alert=True)
        return
    await query.message.edit_text(
        f"📚 *{deck['name']}*\n\nЧто будем делать?",
        reply_markup=deck_actions_kb(deck_id),
        parse_mode="Markdown",
    )
    await query.answer()


@router.callback_query(F.data == "deck:back")
async def cb_back_decks(query: CallbackQuery) -> None:
    decks = await get_user_decks(query.from_user.id)
    if not decks:
        await query.message.edit_text(
            "У тебя пока нет колод.",
            reply_markup=decks_kb([], action="view"),
        )
    else:
        await query.message.edit_text("Твои колоды:", reply_markup=decks_kb(decks))
    await query.answer()


@router.callback_query(F.data.startswith("deck:delete:"))
async def cb_delete_deck_ask(query: CallbackQuery) -> None:
    deck_id = int(query.data.split(":")[2])
    deck = await get_deck(deck_id)
    if not deck or deck["user_id"] != query.from_user.id:
        await query.answer("Колода не найдена", show_alert=True)
        return
    await query.message.edit_text(
        f"Удалить колоду «{deck['name']}» со всеми карточками?",
        reply_markup=deck_delete_confirm_kb(deck_id),
    )
    await query.answer()


@router.callback_query(F.data.startswith("deck:delete_yes:"))
async def cb_delete_deck_yes(query: CallbackQuery) -> None:
    deck_id = int(query.data.split(":")[2])
    deck = await get_deck(deck_id)
    if not deck or deck["user_id"] != query.from_user.id:
        await query.answer("Колода не найдена", show_alert=True)
        return
    await delete_deck(deck_id)
    decks = await get_user_decks(query.from_user.id)
    if not decks:
        await query.message.edit_text(
            "Колода удалена. Колод больше нет.",
            reply_markup=decks_kb([], action="view"),
        )
    else:
        await query.message.edit_text("Колода удалена. Твои колоды:", reply_markup=decks_kb(decks))
    await query.answer("Колода удалена")


@router.callback_query(F.data.startswith("deck:list:"))
async def cb_list_cards(query: CallbackQuery) -> None:
    deck_id = int(query.data.split(":")[2])
    deck = await get_deck(deck_id)
    if not deck or deck["user_id"] != query.from_user.id:
        await query.answer("Колода не найдена", show_alert=True)
        return
    cards = await get_cards_by_deck(deck_id, limit=30)
    if not cards:
        await query.message.answer("В колоде ещё нет карточек.")
    else:
        lines = [f"📋 *{deck['name']}* — карточек: {len(cards)} (первые 30)\n"]
        for i, c in enumerate(cards, 1):
            q = c["question"].replace("*", "").replace("_", "")
            a = c["answer"].replace("*", "").replace("_", "")
            lines.append(f"{i}. *{q}* — _{a}_")
        await query.message.answer("\n".join(lines), parse_mode="Markdown")
    await query.answer()
