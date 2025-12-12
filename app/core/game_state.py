# app/core/game_state.py
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Hashable, Optional, Set
from app.core.enums import Phase

MAX_DAYS = 2

@dataclass
class GameState:
    # 基礎狀態
    is_running: bool = False
    day: int = 1
    phase: Phase = Phase.AI_CHAT
    phase_tick: int = 0
    phase_timeup: bool = False
    
    # 設定
    max_phase_ticks: Dict[Phase, int] = field(default_factory=lambda: {
        Phase.AI_CHAT: 10,
        Phase.PLAYER_TURN: 0, 
        Phase.GAME_OVER: 0,
    })

    # 資料儲存
    chat_sessions: Dict[str, str] = field(default_factory=dict)
    chat_meta: Dict[Tuple[str, str], dict] = field(default_factory=dict) # [補回] meta
    player_pairs: List[Tuple[str, str]] = field(default_factory=list)
    ai_chat_seated: bool = False
    
    day_partner_history: Dict[str, Set[str]] = field(default_factory=dict)
    final_results: List[dict] = field(default_factory=list)
    
    # 策略設定
    phase_session_policy: Dict[Phase, bool] = field(default_factory=lambda: {
        Phase.AI_CHAT: True,
        Phase.PLAYER_TURN: False,
    })

    # === [補回] 資料操作輔助方法 (Data Helpers) ===

    def reset(self):
        self.is_running = False
        self.day = 1
        self.phase = Phase.AI_CHAT
        self.phase_tick = 0
        self.phase_timeup = False
        self.player_pairs = []
        self.ai_chat_seated = False
        self.final_results = []
        self.chat_sessions.clear()
        self.chat_meta.clear()
        self.day_partner_history.clear()

    def _pair_key(self, a: str, b: str) -> Tuple[str, str]:
        return tuple(sorted((a, b)))

    def set_player_pairs(self, pairs: List[Tuple[str, str]]) -> None:
        """API 呼叫此方法來設定配對"""
        self.player_pairs = pairs
        self.ai_chat_seated = False
        self.clear_chat_sessions()

    def set_chat_session(self, char1: str, char2: str) -> None:
        self.chat_sessions[char1] = char2
        self.chat_sessions[char2] = char1
        # 初始化 meta (簡單版)
        key = self._pair_key(char1, char2)
        if key not in self.chat_meta:
            self.chat_meta[key] = {"turn_count": 0}

    def clear_chat_sessions(self) -> None:
        self.chat_sessions.clear()
        self.chat_meta.clear()
    
    def get_chat_partner(self, char_name: str) -> Optional[str]:
        return self.chat_sessions.get(char_name)

    def mark_pair_finished_today(self, a: str, b: str) -> None:
        if not a or not b: return
        self.day_partner_history.setdefault(a, set()).add(b)
        self.day_partner_history.setdefault(b, set()).add(a)

    def has_talked_with_today(self, a: str, b: str) -> bool:
        if not a or not b: return False
        return b in self.day_partner_history.get(a, set())

    def end_chat_session(self, char_name: str) -> None:
        target = self.chat_sessions.pop(char_name, None)
        if target and self.chat_sessions.get(target) == char_name:
            del self.chat_sessions[target]
        
        if target:
            self.mark_pair_finished_today(char_name, target)

# 全域實例
game_state = GameState()