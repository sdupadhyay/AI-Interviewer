from fastapi import FastAPI
from fastapi.responses import FileResponse
from app.routes.sessions import router as sessions_router

app = FastAPI(title="AI Interview")


@app.get("/")
async def read_index():
    return FileResponse("index.html")


app.include_router(sessions_router)