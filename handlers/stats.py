"""Статистика и график за последние 7 дней."""

import io
from datetime import datetime, timedelta, timezone

import matplotlib
matplotlib.use("Agg")  # без GUI
import matplotlib.pyplot as plt

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, Message

from db import ensure_user, get_stats

router = Router(name="stats")


@router.message(Command("stats"))
@router.message(F.text == "📊 Статистика")
async def cmd_stats(message: Message) -> None:
    await ensure_user(message.from_user.id, message.from_user.username)
    stats = await get_stats(message.from_user.id)
    text = (
        "📊 *Твоя статистика*\n\n"
        f"Всего карточек: *{stats['total']}*\n"
        f"Новых (ещё не учил): *{stats['new']}*\n"
        f"На повторении сейчас: *{stats['due']}*\n"
        f"Выучено (3+ повторов): *{stats['learned']}*"
    )

    if stats["total"] == 0:
        await message.answer(
            text + "\n\nДобавь карточки, чтобы видеть прогресс!",
            parse_mode="Markdown",
        )
        return

    # график повторений за 7 дней
    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    history = dict(stats["history"])
    counts = [history.get(d.isoformat(), 0) for d in days]
    labels = [d.strftime("%d.%m") for d in days]

    fig, ax = plt.subplots(figsize=(7, 4), dpi=100)
    bars = ax.bar(labels, counts, color="#4a90e2", edgecolor="#2a5a8a")
    ax.set_title("Повторения за последние 7 дней", fontsize=13)
    ax.set_ylabel("Карточек повторено")
    ax.grid(axis="y", alpha=0.3)
    for bar, c in zip(bars, counts):
        if c > 0:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height(),
                str(c),
                ha="center",
                va="bottom",
            )
    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)

    photo = BufferedInputFile(buf.read(), filename="stats.png")
    await message.answer_photo(photo=photo, caption=text, parse_mode="Markdown")
