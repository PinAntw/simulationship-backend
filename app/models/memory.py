from typing import Optional
from sqlmodel import Field, SQLModel

class CharacterMemory(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    
    owner_id: int = Field(index=True)  # 誰記住的 (Observer)
    target_id: int = Field(index=True) # 關於誰的 (Subject)
    
    content: str  # 記憶內容 (ex. "喜歡喝咖啡", "覺得他有點沒禮貌")
