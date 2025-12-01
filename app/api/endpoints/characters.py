from fastapi import APIRouter, HTTPException
from sqlmodel import select, Session # [新增]
from app.db.session import engine    # [新增]
from app.models.character import Character
from app.services import character_service
from app.core.game_state import game_state
import random

router = APIRouter()

@router.get("/")
def list_characters():
    return character_service.get_all()

@router.post("/")
def add_character(char_data: Character):
    if game_state.is_running:
        raise HTTPException(status_code=400, detail="遊戲進行中，無法新增角色")
    
    # ==========================================
    # [新增] 檢查名字是否重複
    # ==========================================
    with Session(engine) as session:
        statement = select(Character).where(Character.name == char_data.name)
        existing_char = session.exec(statement).first()
        
        if existing_char:
            # 如果找得到，直接報錯回傳 400
            raise HTTPException(
                status_code=400, 
                detail=f"名字 '{char_data.name}' 已經有人使用了，請換一個！"
            )

    # 隨機座標
    char_data.x = random.randint(100, 700)
    char_data.y = random.randint(100, 500)
    
    return character_service.create(char_data)