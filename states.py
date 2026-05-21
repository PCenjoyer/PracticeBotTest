"""FSM-состояния для диалогов с пользователем."""

from aiogram.fsm.state import State, StatesGroup


class NewDeck(StatesGroup):
    waiting_name = State()


class AddCard(StatesGroup):
    waiting_question = State()
    waiting_answer = State()


class Training(StatesGroup):
    in_progress = State()


class SettingsState(StatesGroup):
    waiting_time = State()
    waiting_tz = State()
