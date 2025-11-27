from typing import Optional
from sqlmodel import Field, SQLModel
from datetime import datetime

class ChatLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    sender: str
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)