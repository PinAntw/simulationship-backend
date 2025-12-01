# simulationship-backend/app/services/ai_engine.py
import ollama
import json
import random
import math
from app.core.map_config import get_zone_name, HOTSPOTS, get_hotspots_text
from app.core.game_phase import GamePhase  # 就算你現在沒用這個 enum，type hint 也無妨


def get_nearby_position(current_x, current_y, radius=150, map_width=800, map_height=600):
    dx = random.randint(-radius, radius)
    dy = random.randint(-radius, radius)
    return int(max(0, min(map_width, current_x + dx))), int(max(0, min(map_height, current_y + dy)))


def is_target_hotspot(tx, ty, tolerance=30):
    for data in HOTSPOTS.values():
        if abs(tx - data['x']) < tolerance and abs(ty - data['y']) < tolerance:
            return True, data['desc']
    return False, ""


def _safe_int(v, default):
    """把 LLM 亂生的東西（None / str / list）轉成 int，失敗就用 default。"""
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str):
        try:
            return int(float(v))
        except ValueError:
            return default
    # list / dict / None / 其他型別都直接 fallback
    return default


def get_ai_decision(
    character_name,
    character_desc,
    current_pos,
    nearby_chars,
    chat_history,
    memory_text,
    current_partner=None,
    phase: GamePhase = GamePhase.AI_CHAT
):
    x, y = current_pos
    current_zone = get_zone_name(x, y)

    # phase 名稱（可能是你的 Phase Enum，也可能是 GamePhase）
    phase_name = getattr(phase, "name", str(phase))
    phase_str = str(phase_name)
    is_ai_chat_phase = (phase_str == "AI_CHAT")

    # 預設變數
    hotspots_info = ""
    nearby_text = ""
    urgent_instruction = ""

    # --- 1. 處理對話歷史 & 傳入訊息 ---
    history_text = ""
    last_speaker = None
    last_content = None
    incoming_message = None

    if chat_history:
        history_lines = []
        for log in chat_history:
            history_lines.append(f"{log.sender}: {log.content}")
        history_text = "--- Recent Conversation (Most recent at bottom) ---\n" + "\n".join(history_lines)

        last_log = chat_history[-1]
        last_speaker = last_log.sender
        last_content = last_log.content

        if last_speaker != character_name:
            incoming_message = f"{last_speaker} said: '{last_content}'"

    # ======================================================
    # 動態上下文切換 (Context Switching)
    # ======================================================
    if current_partner:
        # 模式 A: 對話專注模式
        hotspots_info = f"(Map info hidden. Focus on {current_partner}.)"
        nearby_text = f"**Focus**: Locked in conversation with {current_partner}."

        action_hint = f"STATUS: Talking to {current_partner}."
        movement_instruction = "Movement: RESTRICTED (0-10px)."

        if incoming_message and last_speaker == current_partner:
            urgent_instruction = f"""
            ### 🔴 URGENT RESPONSE RULES
            Your partner ({current_partner}) just said: "{last_content}"

            **STRICT CONSTRAINTS:**
            1. 🚫 NO ECHOING: Do NOT repeat "{last_content[:15]}..." back.
            2. 🚫 NO EMPTY AGREEMENT: Do NOT start with "Sounds like", "That sounds", "I agree", "Okay".
            3. ✅ ADD NEW INFO: Add a concrete Time / Place / Emotion / Action.
            """
    else:
        # 模式 B: 探索模式
        hotspots_info = get_hotspots_text()
        nearby_text = f"Nearby people: {', '.join(nearby_chars)}" if nearby_chars else "No one nearby."
        action_hint = "Action: 'move' or 'talk'."

        if nearby_chars:
            action_hint = "Action: You can start a chat or move."
        else:
            action_hint = "Action: MUST be 'move'."

        if last_speaker == character_name:
            action_hint = "Action: PREFER 'move'. You just spoke. Wait."

        movement_instruction = "Movement: Free. You can travel to Hotspots or wander."

    # === Phase 說明 ===
    if is_ai_chat_phase:
        phase_instruction = """
        ### GAME PHASE: AI_CHAT
        - You are in a FIXED chat round.
        - You MUST focus on talking with your current partner.
        - You MUST set "action": "talk".
        - You SHOULD NOT wander around or go to new places in this phase.
        """
    else:
        phase_instruction = """
        ### GAME PHASE: FREE_CHAT
        - You may move around, explore hotspots, or start / join conversations.
        """

    # --- 3. System Prompt ---
    system_prompt = f"""
    You are "{character_name}".
    Description: {character_desc}

    ### GAME CONTEXT
    - Phase: {phase_str}
    - Location: {current_zone}
    - {nearby_text}
    - Current Chat Partner: {current_partner if current_partner else "None"}

    {phase_instruction}
    {hotspots_info}
    {memory_text}
    {history_text}

    {urgent_instruction}

    ### INSTRUCTIONS
    1. {action_hint}
    2. {movement_instruction}
    3. Conversation Style:
       - "YES, AND...": Accept what they said, and immediately add a new idea.
       - Be concise: each sentence under 20 words.
       - Move the plot: decide and act, don't only plan forever.
       - Ending: If a plan is set, say "Let's go" or "Bye" and set conversation_status to "END".

    ### RESPONSE FORMAT (JSON)
    - "thought": string, your inner thinking (what NEW info you add)
    - "action": "move" or "talk"
    - "target_x": int
    - "target_y": int
    - "content": string (max 25 words, no boring openers)
    - "conversation_status": "CONTINUE" or "END"
    - "new_memory": {{ "target_name": "Name", "content": "Fact" }} or null
    """

    try:
        response = ollama.chat(
            model='llama3',
            format='json',
            messages=[{'role': 'system', 'content': system_prompt}],
            options={
                'temperature': 0.9,
                'repeat_penalty': 1.3,
                'top_k': 50,
                'top_p': 0.95
            }
        )

        decision = json.loads(response['message']['content'])

        # ==========
        # 後處理安全網
        # ==========
        # 1) action 正規化
        raw_action = str(decision.get("action", "")).lower()
        if raw_action not in ("move", "talk"):
            raw_action = "talk" if (is_ai_chat_phase or current_partner) else "move"
        decision["action"] = raw_action

        # 2) coordinates 正規化，避免 None / list / str
        decision["target_x"] = _safe_int(decision.get("target_x"), x)
        decision["target_y"] = _safe_int(decision.get("target_y"), y)

        # 3) conversation_status 預設
        if "conversation_status" not in decision:
            decision["conversation_status"] = "CONTINUE"

        # === Phase-based 修正 ===
        if is_ai_chat_phase:
            # 第一階段：硬性規定一定要 talk
            decision["action"] = "talk"
            # 位置就算 LLM 亂給，也會在 game_engine 被吃掉，不讓他動
        else:
            # 非 AI_CHAT：處理 move + hotspot 的邏輯
            if decision["action"] == "move":
                tx = decision["target_x"]
                ty = decision["target_y"]
                is_hotspot, _ = is_target_hotspot(tx, ty)
                dist = math.sqrt((tx - x) ** 2 + (ty - y) ** 2)
                if not is_hotspot and (dist > 150 or dist == 0):
                    nx, ny = get_nearby_position(x, y, radius=100)
                    decision["target_x"], decision["target_y"] = nx, ny

        # === 對話中 partner 的特殊處理 ===
        if current_partner:
            # 不結束就一定保持 talk
            if decision["conversation_status"] != "END":
                decision["action"] = "talk"
                # 限制不要亂跑太遠（但位置事實上會在 game_engine 再控一次）
                dist = math.sqrt(
                    (decision["target_x"] - x) ** 2 +
                    (decision["target_y"] - y) ** 2
                )
                if dist > 20:
                    decision["target_x"] = x + random.randint(-5, 5)
                    decision["target_y"] = y + random.randint(-5, 5)

        # [最終防線] 檢查 "Sounds like..." 這種開頭
        content = decision.get("content", "") or ""
        if content:
            lower_content = content.lower()
            banned_starts = ["sounds like", "that sounds", "i agree", "ok", "yeah"]
            for ban in banned_starts:
                if lower_content.startswith(ban):
                    decision["thought"] = (decision.get("thought") or "") + " (Removed boring opener)"
                    # 不強制改掉內容，先只打註記

        # 鸚鵡學舌檢查：如果把對方上一句幾乎整段抄回來，就換成 fallback
        if decision["action"] == "talk" and incoming_message:
            if last_content and len(last_content) > 10:
                if last_content in decision.get("content", ""):
                    decision["content"] = "I definitely agree with that specific point."

        return decision

    except Exception as e:
        print(f"⚠️ AI Error: {e}")
        return {
            "thought": "Error handler",
            "action": "move",
            "target_x": x,
            "target_y": y,
            "content": None,
            "conversation_status": "END",
            "new_memory": None
        }
