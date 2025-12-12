# app/core/agent.py
import asyncio
import math
import random
from typing import List

from app.core.map_config import get_zone_name
from app.core.game_config import MAP_WIDTH, MAP_HEIGHT, MAP_PADDING
from app.services import ai_engine, chat_service, memory_service, character_service
from app.core.game_state import game_state
from app.core.enums import Phase


class Agent:
    def __init__(self, character_model):
        self.char = character_model
        # 暫存感知資訊
        self.sense_data: dict = {}
        # 暫存 LLM 決策結果
        self.current_decision: dict = {}

    @property
    def name(self) -> str:
        return self.char.name

    @property
    def id(self):
        return self.char.id

    async def sense(self, all_characters: List) -> None:
        """
        A. 感知階段：收集環境資訊
        - 區域 / 位置
        - 附近可見角色
        - 可聽到的對話
        - 記憶
        - 目前是否已經鎖定對話對象
        """
        my_zone = get_zone_name(self.char.x, self.char.y)

        # 1. 聽覺 (Audible Chats)
        audible_history = []  # 目前不使用任何對話紀錄

        # 2. 記憶 (Memory)
        memory_text = memory_service.get_memories_grouped_by_name(self.char.id)

        # 3. 視覺 (Nearby People)
        nearby_names = []
        for other in all_characters:
            if self.char.id == other.id:
                continue
            dist = math.dist([self.char.x, self.char.y], [other.x, other.y])
            other_zone = get_zone_name(other.x, other.y)
            # 同一區且距離近才看得到
            if dist < 200 and my_zone == other_zone:
                nearby_names.append(other.name)
                
        # 3. 對話對象 & 對話紀錄（僅限兩人）
        current_partner = game_state.get_chat_partner(self.name)

        if current_partner:
            # 只取「我 + 對方」最近 2 句
            pair_history = chat_service.get_pair_chats(self.name, current_partner, limit=2)
        else:
            pair_history = []

        self.sense_data = {
            "nearby_names": nearby_names,
            "chat_history": pair_history,
            "memory_text": memory_text,
            # 目前對話鎖定仍然用 name 當 key（之後你可以考慮改成 id）
            "current_partner": game_state.get_chat_partner(self.name),
        }

    async def think(self, current_phase: Phase) -> dict:
        """
        B. 決策階段：呼叫 AI Engine (跑在 Thread Pool)
        """
        decision = await asyncio.to_thread(
            ai_engine.get_ai_decision,
            character_name=self.char.name,
            character_desc=self.char.personality,
            current_pos=(self.char.x, self.char.y),
            nearby_chars=self.sense_data.get("nearby_names", []),
            chat_history=self.sense_data["chat_history"],  # <== 用兩人對話的前兩句
            memory_text=self.sense_data.get("memory_text", ""),
            current_partner=self.sense_data.get("current_partner"),
            phase_str=current_phase.name,
        )
        # 可以在這裡做一層 normalize，避免 key 缺失
        decision.setdefault("thought", "")
        decision.setdefault("action", "move")
        decision.setdefault("target_x", self.char.x)
        decision.setdefault("target_y", self.char.y)
        decision.setdefault("content", "")
        decision.setdefault("conversation_status", "CONTINUE")

        self.current_decision = decision
        return decision

    async def act(self, manager, current_phase: Phase):
        """E. 行動階段：執行移動、說話、記憶寫入、廣播"""
        decision = self.current_decision or {}
        
        action = decision.get("action")
        content = decision.get("content")
        conv_status = decision.get("conversation_status", "CONTINUE")

        nearby_names = self.sense_data.get("nearby_names") or []
        current_partner = self.sense_data.get("current_partner")

        # --- 1. 規則修正 (環境限制) ---
        # 如果不是 AI_CHAT 且想說話但附近完全沒人、也沒有對話對象 -> 強制改成移動
        if (
            current_phase is not Phase.AI_CHAT
            and action == "talk"
            and not nearby_names
            and not current_partner
        ):
            action = "move"
            content = None
            decision["action"] = "move"
            decision["content"] = None

            base_thought = decision.get("thought") or ""
            decision["thought"] = base_thought + " (No one nearby, switching to move)"
            decision["target_x"] = self.char.x + random.randint(-30, 30)
            decision["target_y"] = self.char.y + random.randint(-30, 30)

        # --- 2. 廣播決策 (Inspector 用) ---
        await manager.broadcast({
            "type": "AGENT_DECISION",
            "payload": {
                "char_id": self.name,
                "char_color": self.char.avatar_color,
                "thought": decision.get("thought", "..."),
                "action": action,
                "target": f"({decision.get('target_x')}, {decision.get('target_y')})",
                "content": content,
                "new_memory": decision.get("new_memory"),
                "conversation_status": conv_status,
            }
        })

        # --- 3. 對話鎖定管理 (Session 管理) ---
        my_partner = current_partner

        # 3-1) 開新 session 的邏輯：
        # 條件：
        #   - action == "talk" 且有 content
        #   - 目前沒有既有 partner（不是在延續舊聊）
        #   - 沒有玩家手動指定配對
        #
        # 額外規則（本 phase 對象冷卻）：
        #   - 只從 nearby_names 中，挑「這個 phase 還沒聊過」的人
        #   - 如果沒有任何新對象可以聊，就改成 move
        if (
            action == "talk"
            and content
            and not my_partner
            and not game_state.player_pairs
        ):
            # 從附近的人裡，過濾掉「今天已經聊過的人」
            candidate_names = [
                name
                for name in nearby_names
                if not game_state.has_talked_with_today(self.name, name)
            ]

            target = candidate_names[0] if candidate_names else None

            if target:
                # 可以開新 session
                game_state.set_chat_session(self.name, target)
                my_partner = target
            else:
                # 今天附近的人都聊過了 → 這次改成走路
                action = "move"
                content = None
                decision["action"] = "move"
                decision["content"] = None
                base_thought = decision.get("thought") or ""
                decision["thought"] = base_thought + " (Already talked with nearby people today, wandering instead)"
                decision["target_x"] = self.char.x + random.randint(-40, 40)
                decision["target_y"] = self.char.y + random.randint(-40, 40)


        # 3-2) 如果 LLM 已經明確說這場對話要 END，就立即結束 session
        if conv_status == "END" and my_partner:
            game_state.end_chat_session(self.name)

        # --- 4. 寫入記憶 (暫時略過實作，只保留介面) ---
        new_mem = decision.get("new_memory")
        if new_mem and isinstance(new_mem, dict):
            # TODO: 這裡之後可以把 target_name 轉成 ID，再呼叫 memory_service.add_memory(...)
            pass

        # --- 5. 真正執行 (Update DB & Broadcast) ---
        if action == "talk" and content:
            # 5-1) 寫入聊天紀錄與角色 thought
            chat_service.save_chat(self.name, content, self.char.x, self.char.y)
            character_service.update_state(
                self.char.id,
                self.char.x,
                self.char.y,
                decision.get("thought"),
            )

            # （如果你有實作 register_session_turn，可以在這裡加輪數邏輯）
            if my_partner and hasattr(game_state, "register_session_turn"):
                ended_by_limit = game_state.register_session_turn(self.name, my_partner)
                if ended_by_limit:
                    # 超過輪數上限，這場對話由系統強制結束
                    conv_status = "END"
                    decision["conversation_status"] = "END"
                    # 同步更新 session 狀態（保險起見）
                    game_state.end_chat_session(self.name)

            # 5-2) 廣播說話事件給前端
            await manager.broadcast({
                "type": "CHARACTER_SPEAK",
                "payload": {"char_id": self.name, "content": content},
                "log": f"{self.name}: {content}",
            })

        else:
            # 移動邏輯：AI_CHAT 階段不讓亂跑，其餘照原本邏輯走
            if current_phase is Phase.AI_CHAT:
                # AI_CHAT 不允許亂跑
                character_service.update_state(
                    self.char.id,
                    self.char.x,
                    self.char.y,
                    "Chatting...",
                )
            else:
                raw_x = decision.get("target_x", self.char.x)
                raw_y = decision.get("target_y", self.char.y)

                # 邊界檢查
                safe_x = int(max(MAP_PADDING, min(MAP_WIDTH - MAP_PADDING, raw_x)))
                safe_y = int(max(MAP_PADDING, min(MAP_HEIGHT - MAP_PADDING, raw_y)))

                updated = character_service.update_state(
                    self.char.id,
                    safe_x,
                    safe_y,
                    decision.get("thought"),
                )
                if updated:
                    # 更新自己的 char 狀態以便下一輪使用
                    self.char = updated
                    await manager.broadcast({
                        "type": "MOVE_CHAR",
                        "payload": {
                            "char_id": self.name,
                            "x": safe_x,
                            "y": safe_y,
                            "color": self.char.avatar_color,
                        },
                        "log": f"{self.name} moved.",
                    })

