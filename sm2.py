"""
Алгоритм интервального повторения SM-2 (SuperMemo 2).

Каждой карточке хранятся три параметра:
  - repetitions: сколько раз подряд успешно вспомнили
  - ef (easiness factor): коэффициент лёгкости, чем выше — тем длиннее интервалы
  - interval: текущий интервал в днях

При оценке quality (0..5) пересчитываем эти параметры
и вычисляем дату следующего показа.
"""

from datetime import datetime, timedelta, timezone

DEFAULT_EF = 2.5
MIN_EF = 1.3

# Маппинг кнопок UI -> quality для SM-2
QUALITY_MAP = {
    "again": 1,   # совсем не помню
    "hard":  3,   # вспомнил с трудом
    "good":  4,   # вспомнил нормально
    "easy":  5,   # вспомнил легко
}


def calculate_next_review(
    quality: int,
    repetitions: int,
    ef: float,
    interval: int,
) -> tuple[int, float, int, datetime]:
    """
    Применить SM-2 к одной карточке.

    Возвращает: (new_repetitions, new_ef, new_interval_days, next_review_dt_utc).
    """
    if quality < 3:
        new_repetitions = 0
        new_interval = 1
    else:
        if repetitions == 0:
            new_interval = 1
        elif repetitions == 1:
            new_interval = 6
        else:
            new_interval = max(1, round(interval * ef))
        new_repetitions = repetitions + 1

    new_ef = ef + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    if new_ef < MIN_EF:
        new_ef = MIN_EF

    next_review = datetime.now(timezone.utc) + timedelta(days=new_interval)
    return new_repetitions, new_ef, new_interval, next_review
