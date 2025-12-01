# simulationship-backend/app/services/game_engine.py
import asyncio
import random
import math

from app.core.game_state import game_state
from app.core.socket_manager import manager
from app.services import ai_engine, character_service, chat_service, memory_service
from app.core.map_config import get_zone_name
from app.core.enums import Phase  # 使用 Phase Enum


async def game_loop():
    print("🚀 遊戲引擎待命中 (Game Engine Standing By)...")
    while True:
        # 1. 檢查遊戲是否正在運行
        if not game_state.is_running:
            await asyncio.sleep(1)
            continue

        # 思考間隔
        await asyncio.sleep(5)

        # 沒有連線的話，不用推進
        if not manager.active_connections:
            continue

        # 2. 讀取當前 phase
        current_phase: Phase = game_state.phase
        print(
            f"🔄 Game Loop Tick - Day {game_state.day}, "
            f"Phase: {current_phase}, Tick: {game_state.phase_tick + 1}"
        )

        # === 廣播目前 Phase 給前端（給上方小標籤用） ===
        await manager.broadcast({
            "type": "GAME_PHASE",
            "payload": {
                "phase": current_phase.name,           # ✅ 轉成字串 "AI_CHAT"
                "phase_tick": game_state.phase_tick,   # 0-based
            }
        })

        # 3. 玩家回合：暫停 AI 決策，只讓前端做互動
        if current_phase is Phase.PLAYER_TURN:
            game_state.tick_phase()
            continue

        # 4. 取得所有角色 & 準備名單
        characters = character_service.get_all()
        name_to_id = {c.name: c.id for c in characters}
        name_to_char = {c.name: c for c in characters}

        # === [AI_CHAT] 第一輪：把玩家指定配對移到同一房間中心，且只做一次 ===
        if (
            current_phase is Phase.AI_CHAT
            and not game_state.ai_chat_seated
            and game_state.player_pairs
        ):
            base_spots = [
                (200, 200),  # Living Room
                (600, 150),  # Kitchen
                (200, 450),  # Bedroom
                (600, 450),  # Garden
            ]
            spot_idx = 0

            game_state.clear_chat_sessions()

            for a, b in game_state.player_pairs:
                if a not in name_to_char or b not in name_to_char:
                    continue

                base_x, base_y = base_spots[spot_idx % len(base_spots)]
                spot_idx += 1

                ax, ay = base_x - 20, base_y
                bx, by = base_x + 20, base_y

                char_a = name_to_char[a]
                char_b = name_to_char[b]

                char_a.x, char_a.y = ax, ay
                char_b.x, char_b.y = bx, by

                updated_a = character_service.update_state(
                    char_a.id, ax, ay, char_a.thought or "就座準備對話"
                )
                updated_b = character_service.update_state(
                    char_b.id, bx, by, char_b.thought or "就座準備對話"
                )

                if updated_a:
                    await manager.broadcast({
                        "type": "MOVE_CHAR",
                        "payload": {
                            "char_id": updated_a.name,
                            "x": updated_a.x,
                            "y": updated_a.y,
                            "color": updated_a.avatar_color
                        },
                        "log": f"{updated_a.name} moved to AI chat spot ({updated_a.x}, {updated_a.y})"
                    })
                if updated_b:
                    await manager.broadcast({
                        "type": "MOVE_CHAR",
                        "payload": {
                            "char_id": updated_b.name,
                            "x": updated_b.x,
                            "y": updated_b.y,
                            "color": updated_b.avatar_color
                        },
                        "log": f"{updated_b.name} moved to AI chat spot ({updated_b.x}, {updated_b.y})"
                    })

                game_state.set_chat_session(a, b)

            # ★ 標記：這個 AI_CHAT phase 已經就座過了，不要再重複
            game_state.ai_chat_seated = True

        # === 廣播 Day / Round / Phase 給前端（Inspector / header 用） ===
        await manager.broadcast({
            "type": "GAME_STATE",
            "payload": {
                "day": game_state.day,
                "round": game_state.phase_tick + 1,
                "phase": game_state.phase.name,   
            }
        })

        # === 之後跑 AI 決策 ===
        for char in characters:
            try:
                # ==========================================
                # A. 感知階段 (Senses)
                # ==========================================
                my_zone = get_zone_name(char.x, char.y)
                audible_history = chat_service.get_audible_chats(char.x, char.y, limit=5)
                memory_text = memory_service.get_memories_grouped_by_name(char.id)

                nearby_names = []
                for other in characters:
                    if char.id == other.id:
                        continue

                    dist = math.dist([char.x, char.y], [other.x, other.y])
                    other_zone = get_zone_name(other.x, other.y)

                    if dist < 200 and my_zone == other_zone:
                        nearby_names.append(other.name)

                # ==========================================
                # B. 決策階段 (Thinking)
                # ==========================================
                my_partner = game_state.get_chat_partner(char.name)

                decision = await asyncio.to_thread(
                    ai_engine.get_ai_decision,
                    char.name,
                    char.personality,
                    (char.x, char.y),
                    nearby_names,
                    audible_history,
                    memory_text,
                    my_partner,      # 目前的對話夥伴
                    current_phase,   # 傳進去給 ai_engine 做提示用
                )

                ai_action = decision.get("action")
                conv_status = decision.get("conversation_status", "CONTINUE")
                content = decision.get("content")

                # ==========================================
                # C. 對話鎖定與狀態管理
                # ==========================================
                # 有玩家配對：不在這裡自動換伴侶
                if (
                    ai_action == "talk"
                    and content
                    and not game_state.player_pairs
                ):
                    target_name = my_partner
                    if not target_name and nearby_names:
                        target_name = nearby_names[0]

                    if target_name:
                        game_state.set_chat_session(char.name, target_name)
                        if not my_partner:
                            print(f"🔒 Session Locked: {char.name} <-> {target_name}")

                if conv_status == "END" and my_partner:
                    game_state.end_chat_session(char.name)
                    print(f"🔓 Session Ended: {char.name} said goodbye to {my_partner}")

                # ==========================================
                # 規則檢查 (Rule Enforcement)
                # ==========================================
                # ⚠️ AI_CHAT phase：完全不改成 move，由後面 Acting 來「吃掉移動」
                if (
                    current_phase is not Phase.AI_CHAT
                    and ai_action == "talk"
                    and not nearby_names
                    and not my_partner
                ):
                    decision["action"] = "move"
                    decision["content"] = None
                    decision["thought"] = (decision.get("thought") or "") + " (想說話但沒人，只好閉嘴並移動)"
                    decision["target_x"] = char.x + random.randint(-30, 30)
                    decision["target_y"] = char.y + random.randint(-30, 30)

                # Inspector 廣播決策
                await manager.broadcast({
                    "type": "AGENT_DECISION",
                    "payload": {
                        "char_id": char.name,
                        "char_color": char.avatar_color,
                        "thought": decision.get("thought", "..."),
                        "action": decision.get("action"),
                        "target": f"({decision.get('target_x')}, {decision.get('target_y')})",
                        "content": decision.get("content"),
                        "new_memory": decision.get("new_memory"),
                        "conversation_status": conv_status
                    }
                })

                # ==========================================
                # D. 記憶處理 (Learning)
                # ==========================================
                new_mem_obj = decision.get("new_memory")
                if new_mem_obj and isinstance(new_mem_obj, dict):
                    target_name = new_mem_obj.get("target_name")
                    mem_content = new_mem_obj.get("content")
                    target_id = name_to_id.get(target_name)
                    if target_id and mem_content:
                        memory_service.add_memory(char.id, target_id, mem_content)

                # ==========================================
                # E. 行動執行 (Acting)
                # ==========================================

                # E-1. 說話 (Talk)
                if decision.get("action") == "talk" and decision.get("content"):
                    content = decision.get("content")
                    chat_service.save_chat(char.name, content, char.x, char.y)
                    thought = decision.get('thought') or "說話中..."
                    character_service.update_state(char.id, char.x, char.y, thought)

                    await manager.broadcast({
                        "type": "CHARACTER_SPEAK",
                        "payload": {"char_id": char.name, "content": content},
                        "log": f"🗣️ {char.name}: {content}"
                    })

                # E-2. 移動 / 其他
                else:
                    # ★ Phase.AI_CHAT：硬吃掉移動，位置不變
                    if current_phase is Phase.AI_CHAT:
                        thought = decision.get('thought') or "專心聊天階段..."
                        character_service.update_state(char.id, char.x, char.y, thought)
                        continue

                    # 其他 phase 正常移動
                    raw_x = decision.get('target_x', char.x)
                    raw_y = decision.get('target_y', char.y)

                    safe_x = int(max(30, min(770, raw_x)))
                    safe_y = int(max(30, min(570, raw_y)))

                    thought = decision.get('thought') or "移動中..."

                    updated = character_service.update_state(char.id, safe_x, safe_y, thought)
                    new_zone = get_zone_name(safe_x, safe_y)

                    if updated:
                        await manager.broadcast({
                            "type": "MOVE_CHAR",
                            "payload": {
                                "char_id": char.name,
                                "x": updated.x,
                                "y": updated.y,
                                "color": updated.avatar_color
                            },
                            "log": f"{char.name} moved to {new_zone} ({safe_x}, {safe_y})"
                        })

            except Exception as e:
                print(f"❌ Error in game loop for {char.name}: {e}")
                continue

        # 這一輪 game_loop 結束 → 暫時不自動換 phase
        # game_state.tick_phase()
