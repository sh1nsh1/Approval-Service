import uvicorn
from fastapi import FastAPI

app = FastAPI()

if __name__ == "__main_":
    uvicorn.run(app, host="0.0.0.0", port=8000)
