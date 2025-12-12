# app/services/game_flow_service.py
from app.core.game_state import game_state, MAX_DAYS
from app.core.enums import Phase
from app.core.socket_manager import manager
from app.services import character_service, scoring_service

class GameFlowService:
    
    async def start_game(self):
        game_state.reset()
        game_state.is_running = True
        await self.broadcast_snapshot()

    async def stop_game(self):
        game_state.is_running = False
        await self.broadcast_snapshot()

    # === 核心狀態機 ===

    async def check_phase_progression(self):
        """每秒被 Engine 呼叫，檢查是否該切換階段"""
        if game_state.phase == Phase.GAME_OVER:
            return

        # 1. 計時
        limit = game_state.max_phase_ticks.get(game_state.phase, 0)
        if limit > 0:
            game_state.phase_tick += 1
            if game_state.phase_tick >= limit:
                # 時間到 -> 切換
                await self.next_phase()
        
        # (如果是 PLAYER_TURN，limit 是 0，就不會自動讀秒切換，等待 API 呼叫 next_phase)

    async def next_phase(self):
        """決定下一個階段是什麼，並執行切換"""
        current = game_state.phase

        if current == Phase.AI_CHAT:
            # 判斷是否為最後一天
            if game_state.day >= MAX_DAYS:
                await self.transition_to(Phase.GAME_OVER)
            else:
                await self.transition_to(Phase.PLAYER_TURN)

        elif current == Phase.PLAYER_TURN:
            # 進入下一天
            game_state.day += 1
            game_state.day_partner_history.clear() # 清空當天紀錄
            await self.transition_to(Phase.AI_CHAT)

    async def transition_to(self, new_phase: Phase):
        """執行狀態切換的副作用 (Side Effects)"""
        print(f"🔄 Transition: {game_state.phase.name} -> {new_phase.name}")
        
        game_state.phase = new_phase
        game_state.phase_tick = 0
        game_state.phase_timeup = False

        # 進入新階段的初始化工作
        if new_phase == Phase.AI_CHAT:
            game_state.ai_chat_seated = False
            game_state.chat_sessions.clear()
        
        elif new_phase == Phase.PLAYER_TURN:
            game_state.chat_sessions.clear()

        elif new_phase == Phase.GAME_OVER:
            game_state.is_running = False
            # 計算分數
            print("🏆 Calculating Final Results...")
            game_state.final_results = scoring_service.compute_final_scores_and_matching()
        
        # [關鍵] 每次切換狀態，強制廣播完整快照，前端絕對不會漏
        await self.broadcast_snapshot()

    # === 廣播管理 ===

    async def broadcast_snapshot(self):
        """
        發送統一的狀態快照 (Snapshot)。
        """
        # [修改] 將 chat_sessions 轉成 list 或 dict 傳出去
        # game_state.chat_sessions 是 { "Alice": "Bob", "Bob": "Alice" }
        # 我們為了前端好處理，可以不處理直接丟出去，或是只丟 unique pairs
        
        payload = {
            "type": "GAME_SNAPSHOT",
            "data": {
                "isRunning": game_state.is_running,
                "phase": game_state.phase.name,
                "day": game_state.day,
                "tick": game_state.phase_tick,
                "results": game_state.final_results,
                "maxDays": MAX_DAYS,
                # [新增] 目前的對話鎖定狀態
                "chatSessions": game_state.chat_sessions 
            }
        }
        await manager.broadcast(payload)

# 實例化
flow_service = GameFlowService()