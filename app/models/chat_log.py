from typing import Optional
from sqlmodel import Field, SQLModel
from datetime import datetime

class ChatLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    sender: str
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    
    # [新增] 紀錄說這句話時的座標，這樣才能判斷聽不聽得到
    x: int = Field(default=0) 
    y: int = Field(default=0)