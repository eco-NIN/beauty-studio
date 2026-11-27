from os import environ
from secrets import token_hex, token_urlsafe

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.auth import MANAGER_COOKIE, Session, create_session, current_session, get_profile, hash_token
from app.database import get_engine

router = APIRouter(prefix="/api/auth/manager", tags=["manager login"])


class Approval(BaseModel):
    code: str = Field(pattern=r"^[A-Fa-f0-9]{12}$")


class Exchange(BaseModel):
    browser_key: str = Field(min_length=43, max_length=43)


@router.post("/start", status_code=201)
def start(response: Response) -> dict:
    code, browser_key = token_hex(6).upper(), token_urlsafe(32)
    with get_engine().begin() as connection:
        connection.execute(text("DELETE FROM manager_logins WHERE expires_at < now()"))
        connection.execute(text("""
            INSERT INTO manager_logins (code_hash, browser_hash, expires_at)
            VALUES (:code, :browser, now() + interval '5 minutes')
        """), {"code": hash_token(code), "browser": hash_token(browser_key)})
    response.headers["Cache-Control"] = "no-store"
    return {"code": code, "browser_key": browser_key, "expires_in": 300}


@router.post("/approve", status_code=204)
def approve(body: Approval, session: Session = Depends(current_session)) -> Response:
    if session.channel != "mini_program":
        raise HTTPException(403, "请在微信小程序确认网页登录。")
    with get_engine().begin() as connection:
        profile = get_profile(connection, session.user_id)
        if not profile["memberships"]:
            raise HTTPException(403, "当前账号没有门店管理权限。")
        result = connection.execute(text("""
            UPDATE manager_logins SET approved_user_id = :user
            WHERE code_hash = :code AND expires_at > clock_timestamp()
                AND approved_user_id IS NULL AND consumed_at IS NULL
        """), {"code": hash_token(body.code.upper()), "user": session.user_id})
        if result.rowcount != 1:
            raise HTTPException(409, "登录码已失效或已确认，请在网页重新生成。")
    return Response(status_code=204)


@router.post("/exchange")
def exchange(body: Exchange, response: Response) -> dict:
    with get_engine().begin() as connection:
        key = hash_token(body.browser_key)
        login = connection.execute(text("""
            SELECT approved_user_id FROM manager_logins
            WHERE browser_hash = :key AND expires_at > clock_timestamp() AND consumed_at IS NULL
            FOR UPDATE
        """), {"key": key}).mappings().one_or_none()
        if login is None:
            raise HTTPException(410, "登录请求已失效，请在网页重新生成。")
        user_id = login["approved_user_id"]
        response.headers["Cache-Control"] = "no-store"
        if user_id is None:
            return {"status": "pending"}
        profile = get_profile(connection, user_id)
        if not profile["memberships"]:
            raise HTTPException(403, "门店权限已变更。")
        connection.execute(text("""
            UPDATE manager_logins SET consumed_at = clock_timestamp() WHERE browser_hash = :key
        """), {"key": key})
        token = create_session(connection, user_id, "manager")

    response.set_cookie(MANAGER_COOKIE, token, max_age=8 * 3600, httponly=True,
                        secure=environ.get("MANAGER_COOKIE_INSECURE") != "true", samesite="strict")
    return {"status": "signed_in", "profile": profile}
