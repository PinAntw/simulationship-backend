import uvicorn
import os

if __name__ == "__main__":
    # 指向 app.main:app
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)