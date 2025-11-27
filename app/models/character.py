from typing import Optional
from sqlmodel import Field, SQLModel

class Character(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    gender: str = "unknown"
    personality: str
    
    # 遊戲狀態
    x: int = 400
    y: int = 300
    status: str = "idle"
    thought: str = "等待遊戲開始..."
    
    # 外觀
    avatar_color: str = "#00ff00"