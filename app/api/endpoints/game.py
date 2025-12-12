# app/api/endpoints/game.py
from fastapi import APIRouter, HTTPException
from app.services import character_service, chat_service, memory_service
from app.core.game_state import game_state
from app.core.enums import Phase
from app.services.scoring_service import compute_final_scores_and_matching
from app.services.game_flow_service import flow_service # [新增] 引入 flow_service

router = APIRouter()

@router.post("/start")
async def start_game(): # 改為 async
    chars = character_service.get_all()
    if len(chars) < 1:
        raise HTTPException(status_code=400, detail="房間沒人")
    
    # 使用 flow_service 確保廣播
    game_state.is_running = True
    await flow_service.broadcast_snapshot()
    
    return {"status": "started"}

@router.post("/stop")
async def stop_game(): # 改為 async
    game_state.is_running = False
    await flow_service.broadcast_snapshot()
    return {"status": "stopped"}

@router.post("/reset")
async def reset_game(): # 改為 async
    game_state.reset()
    character_service.clear_all()
    chat_service.clear_all()
    memory_service.clear_all()
    
    await flow_service.broadcast_snapshot()
    return {"status": "reset"}

@router.post("/next-round")
async def next_round(): # 改為 async
    # 只在 Host Phase 才允許
    if game_state.phase is not Phase.PLAYER_TURN:
        return {"status": "ignored", "reason": "not in host phase"}

    # [關鍵修改] 呼叫 flow_service 進行狀態切換
    await flow_service.next_phase()
    
    return {"status": "ok", "phase": game_state.phase.name, "day": game_state.day}

@router.post("/end_game")
async def end_game(): # 改為 async
    """
    強制結束遊戲並進行配對評分。
    """
    # 直接利用 flow_service 切換到 GAME_OVER (它會自動計算分數並廣播)
    await flow_service.transition_to(Phase.GAME_OVER)
    
    return {"status": "ended", "results": game_state.final_results}

@router.get("/results")
def get_results():
    """
    取得最後的配對結果
    """
    if not game_state.final_results and game_state.phase == Phase.GAME_OVER:
        # 補救措施：如果是在結束狀態但沒結果，算一次
        game_state.final_results = compute_final_scores_and_matching()

    return {"results": game_state.final_results, "day": game_state.day}