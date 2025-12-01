# simulationship-backend/app/services/chat_service.py
from sqlmodel import Session, select, delete
from app.db.session import engine
from app.models.chat_log import ChatLog
# [新增] 引入區域判斷
from app.core.map_config import get_zone_name

def save_chat(sender: str, content: str, x: int, y: int):
    with Session(engine) as session:
        log = ChatLog(sender=sender, content=content, x=x, y=y)
        session.add(log)
        session.commit()

# [關鍵修改] 聽覺計算：加上區域判斷
def get_audible_chats(observer_x: int, observer_y: int, limit: int = 10):
    with Session(engine) as session:
        statement = select(ChatLog).order_by(ChatLog.timestamp.desc()).limit(20)
        logs = session.exec(statement).all()
        
        # 我在哪個房間？
        observer_zone = get_zone_name(observer_x, observer_y)

        audible_logs = []
        for log in logs:
            # 這句話是在哪個房間說的？
            log_zone = get_zone_name(log.x, log.y)
            
            # 只有 "同一個房間" 的對話才聽得到
            # (如果你希望大房間內太遠也聽不到，可以保留 dist < 200)
            if observer_zone == log_zone:
                audible_logs.append(log)
        
        return list(reversed(audible_logs[:limit]))

def clear_all():
    with Session(engine) as session:
        session.exec(delete(ChatLog))
        session.commit()