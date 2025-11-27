from fastapi import APIRouter, HTTPException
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
        raise HTTPException(status_code=400, detail="遊戲進行中無法新增")
    
    # 覆蓋為隨機座標
    char_data.x = random.randint(100, 700)
    char_data.y = random.randint(100, 500)
    return character_service.create(char_data)