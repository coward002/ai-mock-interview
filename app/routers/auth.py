"""登录与会话：单账号密码，与 .env 中 AUTH_USERNAME / AUTH_PASSWORD 对应。"""

from __future__ import annotations

import hmac

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.responses import FileResponse

from app.config import settings
from app.services.paths import PROJECT_ROOT

router = APIRouter(tags=["auth"])


class LoginBody(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


@router.get("/login")
def login_page():
    """登录页（未配置账号密码时仍可打开，但无法通过校验）。"""
    path = PROJECT_ROOT / "static" / "login.html"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="未找到登录页")
    return FileResponse(path, headers={"Cache-Control": "no-store, max-age=0"})


@router.get("/auth/me")
def auth_me(request: Request):
    if not settings.auth_enabled():
        return {"authenticated": False, "auth_configured": False}
    user = request.session.get("user")
    if not user:
        raise HTTPException(status_code=401, detail="未登录")
    return {"authenticated": True, "user": str(user)}


@router.post("/auth/login")
def auth_login(request: Request, body: LoginBody):
    if not settings.auth_enabled():
        raise HTTPException(status_code=503, detail="未配置登录账号，请在 .env 设置 AUTH_USERNAME 与 AUTH_PASSWORD")
    expected_u = str(settings.auth_username).strip()
    expected_p = str(settings.auth_password)
    if body.username.strip() != expected_u:
        raise HTTPException(status_code=401, detail="账号或密码错误")
    if len(body.password) != len(expected_p) or not hmac.compare_digest(body.password, expected_p):
        raise HTTPException(status_code=401, detail="账号或密码错误")
    request.session["user"] = expected_u
    return {"ok": True}


@router.post("/auth/logout")
def auth_logout(request: Request):
    request.session.clear()
    return {"ok": True}


@router.get("/auth/check")
def auth_check(request: Request):
    """供登录页判断：未启用登录时直接进工作台。"""
    if not settings.auth_enabled():
        return {"skip_login": True}
    if request.session.get("user"):
        return {"skip_login": False, "authenticated": True}
    return {"skip_login": False, "authenticated": False}
