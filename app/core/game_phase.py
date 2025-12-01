# simulationship-backend/app/core/game_phase.py
from __future__ import annotations
from enum import Enum


class GamePhase(str, Enum):
    """
    遊戲的回合階段定義：
    - AI_CHAT: AI 自己配對聊天的回合
    - FREE_CHAT: 自由聊天回合（你之後可以開放更多亂入）
    - PLAYER_TURN: 玩家 / 主持人回合
    """
    AI_CHAT = "AI_CHAT"
    FREE_CHAT = "FREE_CHAT"
    PLAYER_TURN = "PLAYER_TURN"


# 回合循環順序：一天 = AI_CHAT → FREE_CHAT → PLAYER_TURN
TURN_SEQUENCE: tuple[GamePhase, ...] = (
    GamePhase.AI_CHAT,
    GamePhase.FREE_CHAT,
    GamePhase.PLAYER_TURN,
)


def next_phase(current: GamePhase | None) -> GamePhase:
    """
    給現在的 phase，回傳下一個。
    - 如果 current 是 None，就從 AI_CHAT 開始。
    """
    if current is None:
        return GamePhase.AI_CHAT

    try:
        idx = TURN_SEQUENCE.index(current)
    except ValueError:
        # 如果傳進來的是奇怪的值，保底回到 AI_CHAT
        return GamePhase.AI_CHAT

    return TURN_SEQUENCE[(idx + 1) % len(TURN_SEQUENCE)]
