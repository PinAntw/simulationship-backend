# app/core/game_config.py


# 遊戲迴圈設定
# 世界基礎 tick：多久檢查一次「誰該決策了」
GAME_TICK_INTERVAL = 1.0  # 秒，建議 0.5 ~ 1.0 就好

# 決策節奏（誰多久思考一次）
IDLE_DECISION_INTERVAL = 8.0   # 不在對話 session 裡的角色：8 秒一次
SESSION_DECISION_INTERVAL = 2.0  # 已在對話 session 裡的角色：3 秒一次


# 地圖設定
MAP_WIDTH = 800
MAP_HEIGHT = 600
MAP_PADDING = 30  # 邊界緩衝

# AI_CHAT 階段的固定座位 (Living Room, Kitchen, Bedroom, Garden)
AI_CHAT_SPOTS = [
    (200, 200),
    (600, 150),
    (200, 450),
    (600, 450),
]