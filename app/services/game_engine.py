import asyncio
from app.core.game_state import game_state
from app.core.socket_manager import manager
from app.services import ai_engine
from app.services import character_service, chat_service

async def game_loop():
    print("🚀 遊戲引擎待命中...")
    while True:
        if not game_state.is_running:
            await asyncio.sleep(1)
            continue
            
        await asyncio.sleep(5) # 思考間隔

        if not manager.active_connections:
            continue

        characters = character_service.get_all()
        recent_history = chat_service.get_recent(limit=5)
        
        for char in characters:
            # 1. 視野計算
            nearby_names = []
            for other in characters:
                if char.id == other.id: continue
                dist = ((char.x - other.x)**2 + (char.y - other.y)**2) ** 0.5
                if dist < 150: nearby_names.append(other.name)

            # 2. AI 決策
            decision = await asyncio.to_thread(
                ai_engine.get_ai_decision, 
                char.name, char.personality, (char.x, char.y), nearby_names, recent_history
            )
            
            # 3. 執行
            if decision.get("action") == "talk" and decision.get("content"):
                content = decision.get("content")
                chat_service.save_chat(char.name, content)
                thought = decision.get('thought') or "正在說話..."

                character_service.update_state(char.id, char.x, char.y, thought)
                
                await manager.broadcast({
                    "type": "CHARACTER_SPEAK",
                    "payload": {"char_id": char.name, "content": content},
                    "log": f"🗣️ {char.name}: {content}"
                })
            else:
                # 移動與空氣牆
                raw_x = decision.get('target_x', char.x)
                raw_y = decision.get('target_y', char.y)
                safe_x = max(30, min(770, raw_x))
                safe_y = max(30, min(570, raw_y))
                thought = decision.get('thought') or "發呆中..."
                updated = character_service.update_state(char.id, safe_x, safe_y, thought)
                if updated:
                    await manager.broadcast({
                        "type": "MOVE_CHAR",
                        "payload": {"char_id": char.name, "x": updated.x, "y": updated.y, "color": char.avatar_color},
                        "log": f"{char.name}: {updated.thought}"
                    })