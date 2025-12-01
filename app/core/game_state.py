# app/core/game_state.py
from app.core.enums import Phase


class GameState:
    def __init__(self):
        self.is_running = False

        # 回合制
        self.day: int = 1
        self.phase: Phase = Phase.AI_CHAT
        self.phase_tick: int = 0

        self.max_phase_ticks = {
            Phase.AI_CHAT: 4,
            Phase.FREE_CHAT: 3,
            Phase.PLAYER_TURN: 2,
        }

        # 對話鎖定
        self.chat_sessions: dict[str, str] = {}

        # 玩家指定配對
        self.player_pairs: list[tuple[str, str]] = []

        # AI_CHAT 是否已經「就座過」
        self.ai_chat_seated: bool = False

    # ===== 對話鎖定 =====
    def set_chat_session(self, char1: str, char2: str):
        self.chat_sessions[char1] = char2
        self.chat_sessions[char2] = char1

    def clear_chat_sessions(self):
        self.chat_sessions.clear()

    def end_chat_session(self, char_name: str):
        target = self.chat_sessions.pop(char_name, None)
        if target and self.chat_sessions.get(target) == char_name:
            del self.chat_sessions[target]

    def get_chat_partner(self, char_name: str):
        return self.chat_sessions.get(char_name)

    # ===== 玩家配對 =====
    def set_player_pairs(self, pairs: list[tuple[str, str]]):
        self.player_pairs = pairs
        # 換了一輪配對，下次進 AI_CHAT 要重新就座
        self.ai_chat_seated = False

    def is_in_player_pair(self, name: str) -> bool:
        return any(a == name or b == name for a, b in self.player_pairs)

    # ===== 回合推進 =====
    def tick_phase(self):
        """每跑完一輪 game_loop 就呼叫一次"""
        self.phase_tick += 1
        if self.phase_tick >= self.max_phase_ticks[self.phase]:
            self.next_phase()

    def next_phase(self):
        if self.phase is Phase.AI_CHAT:
            self.phase = Phase.FREE_CHAT
        elif self.phase is Phase.FREE_CHAT:
            self.phase = Phase.PLAYER_TURN
        else:
            # PLAYER_TURN 結束 → 下一天
            self.day += 1
            self.phase = Phase.AI_CHAT

        self.phase_tick = 0

        # 只要一進 AI_CHAT，就標記成「尚未就座」
        if self.phase is Phase.AI_CHAT:
            self.ai_chat_seated = False


# 全域 instance
game_state = GameState()
