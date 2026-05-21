"""Добавление карточек (вопрос/ответ)."""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from db import create_card, ensure_user, get_deck, get_user_decks
from keyboards import decks_kb
from states import AddCard

router = Router(name="cards")


@router.message(Command("addcard"))
@router.message(F.text == "➕ Добавить карточку")
async def cmd_add_card(message: Message, state: FSMContext) -> None:
    await ensure_user(message.from_user.id, message.from_user.username)
    await state.clear()
    decks = await get_user_decks(message.from_user.id)
    if not decks:
        await message.answer("Сначала создай колоду — /newdeck")
        return
    await message.answer(
        "В какую колоду добавим карточку?",
        reply_markup=decks_kb(decks, action="add"),
    )


@router.callback_query(F.data.startswith("deck:add:"))
async def cb_add_to_deck(query: CallbackQuery, state: FSMContext) -> None:
    deck_id = int(query.data.split(":")[2])
    deck = await get_deck(deck_id)
    if not deck or deck["user_id"] != query.from_user.id:
        await query.answer("Колода не найдена", show_alert=True)
        return
    await state.set_state(AddCard.waiting_question)
    await state.update_data(deck_id=deck_id, deck_name=deck["name"])
    await query.message.answer(
        f"Добавляем карточку в «{deck['name']}».\n\n"
        f"Введи *вопрос* (или то, что хочешь запомнить).\n"
        f"Отменить — /cancel",
        parse_mode="Markdown",
    )
    await query.answer()


@router.message(AddCard.waiting_question)
async def card_question(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if not text or len(text) > 1000:
        await message.answer("Вопрос должен быть от 1 до 1000 символов.")
        return
    await state.update_data(question=text)
    await state.set_state(AddCard.waiting_answer)
    await message.answer("Теперь введи *ответ*:", parse_mode="Markdown")


@router.message(AddCard.waiting_answer)
async def card_answer(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if not text or len(text) > 1000:
        await message.answer("Ответ должен быть от 1 до 1000 символов.")
        return
    data = await state.get_data()
    await create_card(data["deck_id"], data["question"], text)
    await state.clear()
    await message.answer(
        f"✅ Карточка добавлена в «{data.get('deck_name', '')}».\n\n"
        f"Ещё одну — /addcard, или тренируйся — /train"
    )
