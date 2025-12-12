# app/core/enums.py
from __future__ import annotations
from enum import Enum, auto


class Phase(str, Enum):
    """
    一天內的三個固定階段：
    - AI_CHAT     : 固定配對聊天階段
    - FREE_CHAT   : 自由走動 / 聊天階段
    - PLAYER_TURN : 玩家介入 matching / 指定配對階段
    """
    AI_CHAT = "AI_CHAT"
    PLAYER_TURN = "PLAYER_TURN"
    GAME_OVER = "GAME_OVER"   


# 一天內的階段循環順序
TURN_SEQUENCE: tuple[Phase, ...] = (
    Phase.AI_CHAT,
    Phase.PLAYER_TURN,
)
