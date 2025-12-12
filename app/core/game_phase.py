# app/core/game_phase.py
"""
相容舊版的 phase helper。

新程式碼請直接使用：
    from app.core.enums import Phase, TURN_SEQUENCE
    from app.core.game_state import game_state
"""

from __future__ import annotations
from app.core.enums import Phase, TURN_SEQUENCE


def next_phase(current: Phase | None) -> Phase:
    """
    給現在的 phase，回傳下一個。
    - 如果 current 是 None，就從 AI_CHAT 開始。
    - 如果值不在 TURN_SEQUENCE 裡，一律回到 AI_CHAT。
    """
    if current is None:
        return Phase.AI_CHAT

    try:
        idx = TURN_SEQUENCE.index(current)
    except ValueError:
        return Phase.AI_CHAT

    return TURN_SEQUENCE[(idx + 1) % len(TURN_SEQUENCE)]
