from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.routers import audio, auth, chat, health, history, interview, report
from app.services.paths import PROJECT_ROOT

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Session 须后于 @app.middleware(登录)，保证请求先经 Session 再读 request.session。

_static = PROJECT_ROOT / "static"
if _static.is_dir():
    app.mount("/static", StaticFiles(directory=str(_static)), name="static")

app.include_router(health.router)
app.include_router(chat.router)
app.include_router(interview.router)
app.include_router(report.router)
app.include_router(history.router)
app.include_router(audio.router)
app.include_router(auth.router)


@app.middleware("http")
async def require_login_for_api(request: Request, call_next):
    if not settings.auth_enabled():
        return await call_next(request)
    path = request.url.path
    public = {
        "/",
        "/health",
        "/login",
        "/docs",
        "/openapi.json",
        "/redoc",
        "/favicon.ico",
    }
    if path in public or path.startswith("/static/") or path.startswith("/docs"):
        return await call_next(request)
    if path.startswith("/auth/"):
        return await call_next(request)
    if path == "/ui" or path.startswith("/ui/"):
        return await call_next(request)
    protected_prefixes = ("/chat", "/interview", "/audio")
    if any(path.startswith(p) for p in protected_prefixes):
        if not request.session.get("user"):
            return JSONResponse({"detail": "未登录或会话已过期"}, status_code=401)
    return await call_next(request)


app.add_middleware(
    SessionMiddleware,
    secret_key=(settings.session_secret or "unsafe-dev-secret").strip(),
    max_age=14 * 24 * 3600,
    same_site="lax",
    https_only=False,
)


@app.get("/")
def root():
    return RedirectResponse("/ui", status_code=302)


@app.get("/ui")
def interview_ui(request: Request):
    if settings.auth_enabled() and not request.session.get("user"):
        return RedirectResponse("/login", status_code=302)
    index = PROJECT_ROOT / "static" / "index.html"
    if not index.is_file():
        return JSONResponse({"detail": "未找到界面文件"}, status_code=404)
    # 避免浏览器长期缓存旧版 HTML/CSS/JS，本地改前端后无需强刷
    return FileResponse(
        index,
        headers={"Cache-Control": "no-store, max-age=0"},
    )
