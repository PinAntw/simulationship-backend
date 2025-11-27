from sqlmodel import create_engine, SQLModel

sqlite_file_name = "simulation.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"

# check_same_thread=False 是 SQLite 在多執行緒環境下的必要設定
engine = create_engine(sqlite_url, connect_args={"check_same_thread": False})

def init_db():
    SQLModel.metadata.create_all(engine)