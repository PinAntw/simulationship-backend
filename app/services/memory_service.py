# simulationship-backend/app/services/memory_service.py
from typing import List, Dict
from sqlmodel import Session, select, delete
from app.db.session import engine
from app.models.memory import CharacterMemory
from app.models.character import Character

def add_memory(owner_id: int, target_id: int, content: str):
    """新增一筆針對某人的記憶"""
    with Session(engine) as session:
        # 簡單防重複 (同樣的內容不要記兩次)
        statement = select(CharacterMemory).where(
            CharacterMemory.owner_id == owner_id,
            CharacterMemory.target_id == target_id,
            CharacterMemory.content == content
        )
        if session.exec(statement).first():
            return

        mem = CharacterMemory(owner_id=owner_id, target_id=target_id, content=content)
        session.add(mem)
        session.commit()
        print(f"🧠 [Memory] User {owner_id} remembers about {target_id}: {content}")

def get_memories_grouped_by_name(owner_id: int) -> str:
    """
    撈出某人的所有記憶，並整理成文字格式給 AI 看
    格式範例:
    - About 志明: 喜歡吃辣, 是工程師
    - About 春嬌: 討厭青椒
    """
    with Session(engine) as session:
        # 1. 撈出記憶
        memories = session.exec(
            select(CharacterMemory).where(CharacterMemory.owner_id == owner_id)
        ).all()
        
        if not memories:
            return "No specific memories about anyone."

        # 2. 撈出所有角色的名字對照表 (ID -> Name)
        chars = session.exec(select(Character)).all()
        id_to_name = {c.id: c.name for c in chars}

        # 3. 分組
        grouped = {}
        for mem in memories:
            target_name = id_to_name.get(mem.target_id, "Unknown")
            if target_name not in grouped:
                grouped[target_name] = []
            grouped[target_name].append(mem.content)

        # 4. 轉成文字
        result = "--- MY MEMORIES OF OTHERS ---\n"
        for name, contents in grouped.items():
            result += f"- About {name}: {', '.join(contents)}\n"
        
        return result

def clear_all():
    with Session(engine) as session:
        session.exec(delete(CharacterMemory))
        session.commit()