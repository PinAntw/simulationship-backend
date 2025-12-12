# app/services/ai_engine.py
import json
import random
import math
import os
import re  # [新增] 用於清理 JSON 字串
import ollama
from openai import OpenAI
from dotenv import load_dotenv  # [新增] 載入環境變數

from app.core.map_config import get_zone_name, HOTSPOTS, get_hotspots_text
from app.core.prompts import SYSTEM_PROMPT_TEMPLATE

# ==========================================
# [修正 1] 強制載入 .env 檔案
# ==========================================
load_dotenv() 

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

openai_client = None
if LLM_PROVIDER == "openai":
    if not OPENAI_API_KEY:
        print("⚠️ [AI Engine] LLM_PROVIDER is 'openai' but OPENAI_API_KEY is missing!")
    else:
        openai_client = OpenAI(api_key=OPENAI_API_KEY)
        print(f"✅ [AI Engine] Using OpenAI API ({OPENAI_MODEL})")
else:
    print(f"✅ [AI Engine] Using Local Ollama ({OLLAMA_MODEL})")


# ==========================================
# [修正 2] JSON 清理工具 (防呆)
# ==========================================
def clean_json_text(text: str) -> str:
    """
    清理 LLM 回傳的 Markdown 格式，只保留 JSON 部分。
    """
    text = text.strip()
    # 移除 ```json ... ``` 包裹
    if text.startswith("```"):
        text = re.sub(r"^```(json)?", "", text, flags=re.IGNORECASE)
        text = text.rstrip("`")
    return text.strip()


# ==========================================
# 2. 統一 LLM 呼叫介面
# ==========================================
def query_llm(system_prompt: str, temperature: float = 0.7) -> dict:
    """
    根據 LLM_PROVIDER 自動路由請求，並回傳解析後的 JSON Dict。
    """
    provider_used = "unknown"
    raw_content = ""

    try:
        # --- 分支 A: OpenAI ---
        if LLM_PROVIDER == "openai" and openai_client:
            provider_used = "openai"
            response = openai_client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[{"role": "system", "content": system_prompt}],
                temperature=temperature,
                response_format={"type": "json_object"}  # 強制 JSON 模式
            )
            raw_content = response.choices[0].message.content

        # --- 分支 B: Ollama (預設) ---
        else:
            provider_used = "ollama"
            response = ollama.chat(
                model=OLLAMA_MODEL,
                format='json',  # 強制 JSON 模式
                messages=[{'role': 'system', 'content': system_prompt}],
                options={'temperature': temperature}
            )
            raw_content = response['message']['content']

        # [修正] 解析前先清理字串
        cleaned_content = clean_json_text(raw_content)
        return json.loads(cleaned_content)

    except json.JSONDecodeError as je:
        print(f"❌ [AI Engine] JSON Parse Error ({provider_used}): {je}")
        print(f"   Raw Content: {raw_content}") # 印出原始內容方便除錯
        return {}
    except Exception as e:
        print(f"❌ [AI Engine] LLM Call Error ({provider_used}): {e}")
        return {}


# ==========================================
# 3. 輔助工具函式 (保持不變)
# ==========================================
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
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str):
        try:
            return int(float(v))
        except ValueError:
            return default
    return default


# ==========================================
# 4. 業務邏輯：戀愛評分
# ==========================================
def score_relationship(
    char_a_name: str,
    char_b_name: str,
    chat_text: str,
    profile_a: str = "",
    profile_b: str = "",
) -> tuple[int, str]:
    """
    給定兩個人的聊天紀錄與簡單自我介紹，
    請 LLM 幫忙評估「戀愛相容度」(0-100) + 一句 summary。
    """
    system_prompt = f"""
You are a dating show judge in a reality TV program.

Two participants, {char_a_name} and {char_b_name}, have talked during several rounds.
You will read their profiles and a subset of their dialogues, and then rate how good they are as a romantic couple.

=== Participant A ===
Name: {char_a_name}
Profile: {profile_a or "N/A"}

=== Participant B ===
Name: {char_b_name}
Profile: {profile_b or "N/A"}

=== Conversation between them ===
{chat_text or "N/A"}

Please output valid JSON only:
- "score": an integer between 0 and 100, higher means better romantic compatibility.
- "summary": a one-sentence explanation in Traditional Chinese (繁體中文) of why you gave this score.

Example JSON:
{{
  "score": 78,
  "summary": "他們有共同的興趣，對話充滿了火花與好奇心。"
}}
    """.strip()

    data = query_llm(system_prompt, temperature=0.3)

    if not data:
        return 50, "Error during AI scoring."

    score_raw = int(data.get("score", 50))
    score = max(0, min(100, score_raw))
    summary = str(data.get("summary", "")).strip()
    return score, summary


# ==========================================
# 5. 業務邏輯：AI 決策 (Think & Act)
# ==========================================
def get_ai_decision(
    character_name,
    character_desc,
    current_pos,
    nearby_chars,
    chat_history,
    memory_text,
    current_partner=None,
    phase_str="AI_CHAT"
):
    x, y = current_pos
    current_zone = get_zone_name(x, y)
    is_ai_chat_phase = (phase_str == "AI_CHAT")

    # --- 準備 Prompt 變數 (保持原邏輯) ---
    hotspots_info = ""
    nearby_text = ""
    urgent_instruction = ""
    action_hint = ""
    movement_instruction = ""
    
    history_text = ""
    last_speaker = None
    last_content = None
    incoming_message = None

    if chat_history:
        history_lines = [f"{log.sender}: {log.content}" for log in chat_history]
        history_text = "--- Recent Conversation ---\n" + "\n".join(history_lines)
        last_log = chat_history[-1]
        last_speaker = last_log.sender
        last_content = last_log.content
        if last_speaker != character_name:
            incoming_message = f"{last_speaker} said: '{last_content}'"

    if current_partner:
        hotspots_info = f"(Map info hidden. Focus on {current_partner}.)"
        nearby_text = f"**Focus**: Locked in conversation with {current_partner}."
        action_hint = f"STATUS: Talking to {current_partner}."
        movement_instruction = "Movement: RESTRICTED (0-10px)."
        if incoming_message and last_speaker == current_partner:
             urgent_instruction = f"""### 🔴 URGENT: Your partner said: "{last_content}". NO ECHOING."""
    else:
        hotspots_info = get_hotspots_text()
        nearby_text = f"Nearby people: {', '.join(nearby_chars)}" if nearby_chars else "No one nearby."
        if nearby_chars:
            action_hint = "Action: You can start a chat or move."
        else:
            action_hint = "Action: MUST be 'move'."
        movement_instruction = "Movement: Free."

    if is_ai_chat_phase:
        phase_instruction = "Phase: AI_CHAT. You MUST focus on talking with your partner. Action: 'talk'."
    else:
        phase_instruction = "Phase: FREE_CHAT. Move freely, explore, or chat."

    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        character_name=character_name,
        character_desc=character_desc,
        phase_str=phase_str,
        current_zone=current_zone,
        nearby_text=nearby_text,
        current_partner=current_partner if current_partner else "None",
        phase_instruction=phase_instruction,
        hotspots_info=hotspots_info,
        memory_text=memory_text,
        history_text=history_text,
        urgent_instruction=urgent_instruction,
        action_hint=action_hint,
        movement_instruction=movement_instruction
    )

    decision = query_llm(system_prompt, temperature=0.9)

    # Fallback
    if not decision:
        return {
            "thought": "Thinking error...",
            "action": "move",
            "target_x": x, "target_y": y,
            "content": None, "conversation_status": "CONTINUE", "new_memory": None
        }

    # --- 後處理邏輯 (保持原邏輯) ---
    raw_action = str(decision.get("action", "")).lower()
    if raw_action not in ("move", "talk"):
        raw_action = "talk" if (is_ai_chat_phase or current_partner) else "move"
    decision["action"] = raw_action

    decision["target_x"] = _safe_int(decision.get("target_x"), x)
    decision["target_y"] = _safe_int(decision.get("target_y"), y)
    
    if "conversation_status" not in decision:
        decision["conversation_status"] = "CONTINUE"

    if is_ai_chat_phase:
        decision["action"] = "talk"
    else:
        if decision["action"] == "move":
            tx, ty = decision["target_x"], decision["target_y"]
            dist = math.sqrt((tx - x) ** 2 + (ty - y) ** 2)
            is_hotspot, _ = is_target_hotspot(tx, ty)
            if not is_hotspot and (dist > 150 or dist == 0):
                nx, ny = get_nearby_position(x, y, radius=100)
                decision["target_x"], decision["target_y"] = nx, ny

    return decision