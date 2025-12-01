# 定義四個區域的範圍與名稱
ZONES = {
    "Living Room": {"x_min": 0, "x_max": 400, "y_min": 0, "y_max": 300, "desc": "放鬆和社交的地方"},
    "Kitchen":     {"x_min": 400, "x_max": 800, "y_min": 0, "y_max": 300, "desc": "充滿食物香氣的地方"},
    "Bedroom":     {"x_min": 0, "x_max": 400, "y_min": 300, "y_max": 600, "desc": "安靜休息的地方"},
    "Garden":      {"x_min": 400, "x_max": 800, "y_min": 300, "y_max": 600, "desc": "戶外透氣的地方"}
}

# [修改] 定義更具話題性的社交熱點
# AI 會傾向移動到這些具體的互動點
HOTSPOTS = {
    "Home Cinema":     {"x": 200, "y": 200, "zone": "Living Room", "desc": "巨大的螢幕，適合一起看電影、追劇或打電動"},
    "Cooking Counter": {"x": 600, "y": 150, "zone": "Kitchen",     "desc": "開放式中島，適合一起做料理、泡咖啡或偷吃東西"},
    "Double Bed":      {"x": 200, "y": 450, "zone": "Bedroom",     "desc": "舒適的雙人床，適合睡覺、休息或講悄悄話"},
    "Romantic Swing":  {"x": 600, "y": 450, "zone": "Garden",      "desc": "花園裡的雙人鞦韆，氣氛浪漫，適合約會或獨處思考"}
}

def get_zone_name(x: int, y: int) -> str:
    """根據座標回傳區域名稱"""
    for zone_name, bounds in ZONES.items():
        if (bounds["x_min"] <= x <= bounds["x_max"] and 
            bounds["y_min"] <= y <= bounds["y_max"]):
            return zone_name
    return "Corridor"

def get_hotspots_text():
    """回傳給 AI 看的熱點列表字串"""
    text = "Key Locations (Hotspots):\n"
    for name, data in HOTSPOTS.items():
        text += f"- {name} ({data['x']}, {data['y']}) in {data['zone']}: {data['desc']}\n"
    return text