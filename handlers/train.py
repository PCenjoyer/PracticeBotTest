"""Режим тренировки: показ карточки, ответ, оценка, переход к следующей."""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from db import (
    ensure_user,
    get_card,
    get_deck,
    get_due_cards,
    get_user_decks,
    log_review,
    update_card_after_review,
)
from keyboards import decks_kb, rate_kb, show_answer_kb
from sm2 import QUALITY_MAP, calculate_next_review
from states import Training

router = Router(name="train")


@router.message(Command("train"))
@router.message(F.text == "🎯 Тренировка")
async def cmd_train(message: Message, state: FSMContext) -> None:
    await ensure_user(message.from_user.id, message.from_user.username)
    await state.clear()
    decks = await get_user_decks(message.from_user.id)
    if not decks:
        await message.answer("Сначала создай колоду и добавь карточки.")
        return
    await message.answer(
        "Выбери колоду для тренировки:",
        reply_markup=decks_kb(decks, action="train"),
    )


@router.callback_query(F.data.startswith("deck:train:"))
async def cb_train_deck(query: CallbackQuery, state: FSMContext) -> None:
    deck_id = int(query.data.split(":")[2])
    deck = await get_deck(deck_id)
    if not deck or deck["user_id"] != query.from_user.id:
        await query.answer("Колода не найдена", show_alert=True)
        return

    cards = await get_due_cards(query.from_user.id, deck_id=deck_id, limit=50)
    if not cards:
        await query.message.answer(
            f"🎉 В колоде «{deck['name']}» сейчас нет карточек на повторение!\n"
            f"Загляни позже или добавь новые: /addcard"
        )
        await query.answer()
        return

    await state.set_state(Training.in_progress)
    await state.update_data(
        queue=[c["card_id"] for c in cards],
        reviewed=0,
        deck_name=deck["name"],
    )
    await query.message.answer(
        f"🎯 Тренировка по «{deck['name']}». К повторению: {len(cards)}."
    )
    await _send_next_card(query.message, state)
    await query.answer()


async def _send_next_card(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    queue: list[int] = data.get("queue", [])
    reviewed: int = data.get("reviewed", 0)

    if not queue:
        await state.clear()
        await message.answer(
            f"✅ Тренировка завершена! Пройдено карточек: {reviewed}."
        )
        return

    card_id = queue[0]
    card = await get_card(card_id)
    if not card:
        # карточку удалили — пропускаем
        await state.update_data(queue=queue[1:])
        await _send_next_card(message, state)
        return

    await message.answer(
        f"❓ {card['question']}",
        reply_markup=show_answer_kb(card_id),
    )


@router.callback_query(F.data.startswith("train:show:"))
async def cb_show_answer(query: CallbackQuery) -> None:
    card_id = int(query.data.split(":")[2])
    card = await get_card(card_id)
    if not card:
        await query.answer("Карточка не найдена", show_alert=True)
        return
    await query.message.edit_text(
        f"❓ {card['question']}\n\n💡 Ответ: {card['answer']}",
        reply_markup=rate_kb(card_id),
    )
    await query.answer()


@router.callback_query(F.data.startswith("train:rate:"))
async def cb_rate_card(query: CallbackQuery, state: FSMContext) -> None:
    parts = query.data.split(":")
    card_id = int(parts[2])
    rating = parts[3]
    quality = QUALITY_MAP.get(rating, 3)

    card = await get_card(card_id)
    if not card:
        await query.answer("Карточка не найдена", show_alert=True)
        return

    new_reps, new_ef, new_interval, next_review_dt = calculate_next_review(
        quality, card["repetitions"], card["ef"], card["interval"],
    )
    await update_card_after_review(
        card_id, new_reps, new_ef, new_interval, next_review_dt.isoformat(),
    )
    await log_review(query.from_user.id, card_id, quality)

    # убираем кнопки у карточки, на которую уже ответили
    try:
        await query.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    data = await state.get_data()
    queue: list[int] = data.get("queue", [])
    reviewed: int = data.get("reviewed", 0)
    if queue and queue[0] == card_id:
        queue = queue[1:]
    # если "не помню" — карточка возвращается в конец очереди этой сессии
    if quality < 3:
        queue.append(card_id)
    await state.update_data(queue=queue, reviewed=reviewed + 1)

    if quality < 3:
        toast = "✓ повторим в конце сессии"
    else:
        toast = f"✓ следующий показ через {new_interval} дн."
    await query.answer(toast)

    await _send_next_card(query.message, state)


@router.callback_query(F.data == "train:stop")
async def cb_stop_train(query: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    reviewed = data.get("reviewed", 0)
    await state.clear()
    try:
        await query.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await query.message.answer(
        f"🛑 Тренировка остановлена. Пройдено: {reviewed} карточек."
    )
    await query.answer()
