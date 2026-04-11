from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.routers import chat, health, history, interview, report, audio
from app.services.paths import PROJECT_ROOT


@asynccontextmanager
async def _lifespan(app: FastAPI):
    if settings.whisper_preload:
        from app.services.audio_analysis import preload_whisper_model

        preload_whisper_model()
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=_lifespan)

_static_dir = PROJECT_ROOT / "static"
if _static_dir.is_dir():
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(chat.router)
app.include_router(interview.router)
app.include_router(report.router)
app.include_router(history.router)
app.include_router(audio.router)


@app.get("/")
def root():
    return {
        "message": settings.app_name,
        "docs": "/docs",
        "ui": "/ui",
        "report": "POST /interview/report",
        "history": "GET /interview/history",
        "stats": "GET /interview/stats/series",
    }


@app.get("/ui")
def interview_ui():
    """简易面试 Web 页（静态资源在 /static）。"""
    index = PROJECT_ROOT / "static" / "index.html"
    if not index.is_file():
        return {"error": "未找到 static/index.html"}
    return FileResponse(index)
