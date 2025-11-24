import asyncio
import json
import random
from typing import List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# 允許跨域請求 (因為 React 在 5173, Python 在 8000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===========================
# 1. 連線管理器 (Connection Manager)
# ===========================
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"新觀眾加入！目前連線數: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        print(f"觀眾離開。目前連線數: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        # 轉成 JSON 字串發送
        json_msg = json.dumps(message)
        for connection in self.active_connections:
            try:
                await connection.send_text(json_msg)
            except:
                pass # 忽略傳送失敗的連線

manager = ConnectionManager()

# ===========================
# 2. 遊戲核心迴圈 (The Game Loop)
# ===========================
async def game_loop():
    print("🚀 遊戲引擎啟動中...")
    while True:
        # 模擬 AI 思考時間 (每 3 秒動一次)
        await asyncio.sleep(3)
        
        # 如果沒有人連線，就省點資源 (選做)
        if not manager.active_connections:
            continue

        # --- 這裡之後會換成 Llama 3 的邏輯 ---
        # 目前先用隨機數模擬
        target_x = random.randint(50, 750)
        target_y = random.randint(50, 550)
        
        print(f"🎲 生成事件: 志明移動到 ({target_x}, {target_y})")

        # 建立事件封包
        event = {
            "type": "MOVE_CHAR",  # 必須跟前端 React 的 case 一模一樣
            "payload": {
                "x": target_x,
                "y": target_y
            },
            "log": f"志明 決定去散步 (座標: {target_x}, {target_y})"
        }

        # 發送給前端
        await manager.broadcast(event)

# ===========================
# 3. 啟動與路由
# ===========================

# 當伺服器啟動時，同時啟動遊戲迴圈
@app.on_event("startup")
async def startup_event():
    asyncio.create_task(game_loop())

@app.get("/")
def read_root():
    return {"status": "Server is running"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # 保持連線，接收前端傳來的訊息 (目前不需要，但必須卡著)
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)