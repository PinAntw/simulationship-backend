# app/api/endpoints/pairing.py
from typing import List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import select, Session

from app.core.game_state import game_state
from app.models.character import Character
from app.db.session import engine  # 依你實際的 engine 位置

# 這裡不要再 prefix="/api" 了，交給外層去加
router = APIRouter(tags=["Pairing"])


class PairItem(BaseModel):
    a: str
    b: str


class PairRequest(BaseModel):
    pairs: List[PairItem]


@router.post("/")
def set_pairs(req: PairRequest):
    """
    玩家指定 AI 配對，例如:
    {
      "pairs": [
        {"a": "Alice", "b": "Bob"},
        {"a": "Carol", "b": "Dave"}
      ]
    }
    """

    # 讀出所有角色名字，做簡單驗證
    with Session(engine) as session:
        chars = session.exec(select(Character)).all()
        valid_names = {c.name for c in chars}

    cleaned_pairs = []
    for p in req.pairs:
        if p.a not in valid_names or p.b not in valid_names:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid pair: {p.a} - {p.b}, character not found."
            )
        if p.a == p.b:
            continue
        cleaned_pairs.append((p.a, p.b))

    if not cleaned_pairs:
        raise HTTPException(status_code=400, detail="No valid pairs provided.")

    # 寫入 GameState
    game_state.set_player_pairs(cleaned_pairs)

    return {
        "status": "ok",
        "pairs": cleaned_pairs,
        "message": "Player pairs updated."
    }
