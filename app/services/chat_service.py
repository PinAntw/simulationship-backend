from sqlmodel import Session, select, delete
from app.db.session import engine
from app.models.chat_log import ChatLog

def save_chat(sender: str, content: str):
    with Session(engine) as session:
        log = ChatLog(sender=sender, content=content)
        session.add(log)
        session.commit()

def get_recent(limit: int = 10):
    with Session(engine) as session:
        statement = select(ChatLog).order_by(ChatLog.timestamp.desc()).limit(limit)
        results = session.exec(statement).all()
        return list(reversed(results))

def clear_all():
    with Session(engine) as session:
        session.exec(delete(ChatLog))
        session.commit()