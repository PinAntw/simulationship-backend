import ollama
import json
import random

def get_ai_decision(character_name, character_desc, current_pos, nearby_chars, chat_history):
    # 1. 整理歷史對話
    history_text = ""
    if chat_history:
        history_text = "--- 最近對話 ---\n" + "\n".join([f"{log.sender}: {log.content}" for log in chat_history])
    
    # 2. 整理附近
    nearby_text = f"附近有：{', '.join(nearby_chars)}" if nearby_chars else "附近沒人"

    # 3. Prompt
    system_prompt = f"""
    你是 "{character_name}"。設定：{character_desc}。
    位置：{current_pos}。
    {nearby_text}
    {history_text}
    請回傳 JSON: thought, action(move/talk), target_x, target_y, content.
    """

    try:
        response = ollama.chat(model='llama3', format='json', messages=[{'role': 'system', 'content': system_prompt}])
        decision = json.loads(response['message']['content'])
        
        # 簡單驗證
        if "action" not in decision: raise ValueError("Missing action")
        return decision

    except Exception as e:
        print(f"⚠️ AI Error: {e}")
        return {
            "thought": "發呆中...",
            "action": "move",
            "target_x": random.randint(50, 750),
            "target_y": random.randint(50, 550)
        }