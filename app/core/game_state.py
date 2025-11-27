class GameState:
    is_running: bool = False

# 單例模式 (Singleton)：整個專案共用這一個實例
game_state = GameState()