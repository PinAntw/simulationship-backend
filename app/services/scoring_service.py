# app/services/scoring_service.py
from typing import List, Tuple, Dict
from sqlmodel import Session, select
from collections import defaultdict

from app.db.session import engine
from app.models.character import Character
from app.models.chat_log import ChatLog
from app.services.ai_engine import score_relationship
from app.core.game_state import game_state

def _pair_key(a: str, b: str) -> Tuple[str, str]:
    return tuple(sorted((a, b)))

def get_pair_chat_history(a_name: str, b_name: str, limit: int = 40) -> List[ChatLog]:
    """
    撈出兩個人之間最近的對話紀錄（只看 sender 在 {a,b} 的訊息）。
    這邊不嚴格分 session，只是抓互相講過話的紀錄。
    """
    with Session(engine) as session:
        stmt = (
            select(ChatLog)
            .where(ChatLog.sender.in_([a_name, b_name]))
            .order_by(ChatLog.timestamp.desc())
        )
        logs = session.exec(stmt).all()

    # filter: 至少要兩個人都有出現，才算有對話
    filtered = []
    has_a = False
    has_b = False
    for log in logs:
        if log.sender == a_name:
            has_a = True
        if log.sender == b_name:
            has_b = True
        filtered.append(log)
        if len(filtered) >= limit:
            break

    if not (has_a and has_b):
        return []

    return list(reversed(filtered))  # 時間從舊到新

def compute_final_scores_and_matching() -> List[Dict]:
    """
    1) 對所有角色 pair 用 LLM 評估分數。
    2) 用 greedy matching 產生最終配對。
       回傳 list: [{ "a": name, "b": name, "score": int, "summary": str }, ...]
    """
    with Session(engine) as session:
        chars: List[Character] = session.exec(select(Character)).all()

    if not chars:
        return []

    # 建立名字 -> Character
    name2char: Dict[str, Character] = {c.name: c for c in chars}
    names = list(name2char.keys())

    # 1) 計算每一 pair 的分數
    pair_scores: Dict[Tuple[str, str], Dict] = {}

    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a = names[i]
            b = names[j]
            logs = get_pair_chat_history(a, b, limit=40)
            if not logs:
                continue

            chat_text = "\n".join(f"{log.sender}: {log.content}" for log in logs)

            profile_a = name2char[a].personality or ""
            profile_b = name2char[b].personality or ""

            score, summary = score_relationship(a, b, chat_text, profile_a, profile_b)
            pair_scores[_pair_key(a, b)] = {
                "a": a,
                "b": b,
                "score": score,
                "summary": summary,
            }

    if not pair_scores:
        return []

    # 2) greedy matching：從最高分開始配對，配過的人就不再參與
    remaining = set(names)
    sorted_pairs = sorted(
        pair_scores.values(), key=lambda x: x["score"], reverse=True
    )

    final_pairs: List[Dict] = []

    for item in sorted_pairs:
        a = item["a"]
        b = item["b"]
        if a not in remaining or b not in remaining:
            continue
        final_pairs.append(item)
        remaining.discard(a)
        remaining.discard(b)

    # 若有奇數個人，可能會剩一個人沒被配對，可以酌情處理
    # 這裡簡單記錄 single
    for name in remaining:
        final_pairs.append({
            "a": name,
            "b": None,
            "score": 0,
            "summary": "No partner assigned.",
        })

    # 存到全域 game_state，方便稍後 GET
    game_state.final_results = final_pairs
    return final_pairs
