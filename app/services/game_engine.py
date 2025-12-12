# app/services/game_engine.py
import asyncio
import time
from app.core.game_state import game_state
from app.services.game_flow_service import flow_service  # 引入 Flow Service
from app.core.socket_manager import manager
from app.services import character_service
from app.core.enums import Phase
from app.core.game_config import (
    GAME_TICK_INTERVAL, 
    AI_CHAT_SPOTS, 
    IDLE_DECISION_INTERVAL, 
    SESSION_DECISION_INTERVAL
)
from app.core.agent import Agent

_last_decision_ts: dict[int, float] = {}
_prev_phase: Phase | None = None

async def game_loop():
    global _prev_phase
    print("🚀 遊戲引擎啟動 (Game Engine Started)")

    while True:
        # 1. 基礎心跳 (Heartbeat)
        await asyncio.sleep(GAME_TICK_INTERVAL)

        # 2. 如果沒人連線，稍微省點資源 (可選)
        if not manager.active_connections:
            continue

        # 3. 處理狀態流轉 (Time Progression)
        #    這會檢查時間是否到了，並自動呼叫 flow_service.transition_to()
        #    也會自動處理 GAME_OVER 的邏輯
        if game_state.is_running:
            await flow_service.check_phase_progression()

        # 4. 輔助廣播 (Tick)
        #    雖然 Snapshot 包含了所有資訊，但為了讓前端倒數計時更滑順，可以單獨送 tick
        if game_state.is_running and game_state.phase != Phase.GAME_OVER:
            await manager.broadcast({
                "type": "TICK",
                "payload": {
                    "phase": game_state.phase.name,
                    "tick": game_state.phase_tick,
                    "day": game_state.day
                }
            })

        # 偵測 Phase 改變 (僅用於重置 AI 思考冷卻時間)
        current_phase = game_state.phase
        if _prev_phase != current_phase:
            _last_decision_ts.clear()
            _prev_phase = current_phase

        # === 以下為 AI 運算區 ===
        
        # 如果是 Host 階段或遊戲結束，不跑 AI
        if current_phase in [Phase.PLAYER_TURN, Phase.GAME_OVER]:
            continue
        
        # 如果遊戲暫停，也不跑 AI
        if not game_state.is_running:
            continue

        # 讀取角色資料
        db_chars = character_service.get_all()
        agents = [Agent(c) for c in db_chars]
        if not agents:
            continue

        # AI_CHAT 特殊邏輯：就座
        if (
            current_phase is Phase.AI_CHAT
            and not game_state.ai_chat_seated
            and game_state.player_pairs
        ):
            await _handle_ai_chat_seating(agents)
            game_state.ai_chat_seated = True
            # 座位安排好後，強制再送一次位置更新 (雖然後面 move 會送，但保險起見)
            continue

        # === 決定誰要思考 (Throttling) ===
        now = time.monotonic()
        agents_to_update: list[Agent] = []

        for agent in agents:
            partner = game_state.get_chat_partner(agent.name)
            in_session = partner is not None
            interval = SESSION_DECISION_INTERVAL if in_session else IDLE_DECISION_INTERVAL

            last_ts = _last_decision_ts.get(agent.id, 0.0)
            if now - last_ts >= interval:
                agents_to_update.append(agent)
                _last_decision_ts[agent.id] = now

        if not agents_to_update:
            continue

        try:
            # A. 感知
            for agent in agents_to_update:
                await agent.sense(db_chars)

            # B. 思考
            print(f"🧠 Agents thinking... ({len(agents_to_update)})")
            await asyncio.gather(
                *[agent.think(current_phase) for agent in agents_to_update]
            )

            # C. 行動
            for agent in agents_to_update:
                await agent.act(manager, current_phase)

        except Exception as e:
            print(f"❌ Error in game loop AI step: {e}")


async def _handle_ai_chat_seating(agents: list[Agent]):
    """處理 AI_CHAT 階段的強制就座邏輯"""
    print("🪑 Arranging seats for AI_CHAT...")
    game_state.clear_chat_sessions()

    agent_map = {a.name: a for a in agents}
    spot_idx = 0

    for name_a, name_b in game_state.player_pairs:
        if name_a not in agent_map or name_b not in agent_map:
            continue

        base_x, base_y = AI_CHAT_SPOTS[spot_idx % len(AI_CHAT_SPOTS)]
        spot_idx += 1

        agent_a = agent_map[name_a]
        agent_b = agent_map[name_b]

        # 更新 DB
        character_service.update_state(agent_a.id, base_x - 20, base_y, "Seated")
        character_service.update_state(agent_b.id, base_x + 20, base_y, "Seated")

        # 鎖定對話
        game_state.set_chat_session(name_a, name_b)

        # 廣播瞬移
        await manager.broadcast({
            "type": "MOVE_CHAR",
            "payload": {
                "char_id": name_a,
                "x": base_x - 20,
                "y": base_y,
                "color": agent_a.char.avatar_color,
            },
            "log": f"{name_a} seated for chat.",
        })
        await manager.broadcast({
            "type": "MOVE_CHAR",
            "payload": {
                "char_id": name_b,
                "x": base_x + 20,
                "y": base_y,
                "color": agent_b.char.avatar_color,
            },
            "log": f"{name_b} seated for chat.",
        })

    await flow_service.broadcast_snapshot()