# app/core/enums.py
from enum import Enum

class Phase(Enum):
    AI_CHAT = "ai_chat"
    FREE_CHAT = "free_chat"
    PLAYER_TURN = "player_turn"
