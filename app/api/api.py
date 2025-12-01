from fastapi import APIRouter
from app.api.endpoints import characters, game, pairing

api_router = APIRouter()

api_router.include_router(characters.router, prefix="/characters", tags=["Characters"])
api_router.include_router(game.router, prefix="", tags=["Game Control"])
api_router.include_router(pairing.router, prefix="/pairs", tags=["Pairing"]) 