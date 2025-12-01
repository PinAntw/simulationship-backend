# simulationship-backend/app/services/character_service.py
from sqlmodel import Session, select, delete
from app.db.session import engine
from app.models.character import Character

def create(char_data: Character):
    with Session(engine) as session:
        session.add(char_data)
        session.commit()
        session.refresh(char_data)
        return char_data

def get_all():
    with Session(engine) as session:
        return session.exec(select(Character)).all()

def clear_all():
    with Session(engine) as session:
        session.exec(delete(Character))
        session.commit()

def update_state(char_id: int, x: int, y: int, thought: str):
    with Session(engine) as session:
        char = session.get(Character, char_id)
        if char:
            char.x = x
            char.y = y
            char.thought = thought if thought else "..."
            session.add(char)
            session.commit()
            session.refresh(char)
            return char
    return None