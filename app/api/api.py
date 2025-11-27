from fastapi import APIRouter
from app.api.endpoints import characters, game

api_router = APIRouter()

api_router.include_router(characters.router, prefix="/characters", tags=["Characters"])
api_router.include_router(game.router, prefix="", tags=["Game Control"]) # start/stop 直接掛在根目錄或 /game 下皆可