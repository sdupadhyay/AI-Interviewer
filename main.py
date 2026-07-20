from fastapi import FastAPI
from app.routes.sessions import router as sessions_router

app = FastAPI(title="AI Interview")


@app.get("/")
async def hello():
    return {"msg": "Hello World"}


app.include_router(sessions_router)