from fastapi import APIRouter, HTTPException
from app.services import character_service, chat_service
from app.core.game_state import game_state

router = APIRouter()

@router.post("/start")
def start_game():
    chars = character_service.get_all()
    if len(chars) < 1:
        raise HTTPException(status_code=400, detail="房間沒人")
    game_state.is_running = True
    return {"status": "started"}

@router.post("/stop")
def stop_game():
    game_state.is_running = False
    return {"status": "stopped"}

@router.post("/reset")
def reset_game():
    game_state.is_running = False
    character_service.clear_all()
    chat_service.clear_all()
    return {"status": "reset"}