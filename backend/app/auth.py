from dataclasses import dataclass
from hashlib import sha256
from os import environ
from secrets import token_urlsafe
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, StringConstraints, field_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.database import get_engine

router = APIRouter(prefix="/api/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)
MANAGER_COOKIE = "beauty_manager_session"


@dataclass(frozen=True)
class Session:
    user_id: UUID
    channel: str
    token_hash: str


class WechatLogin(BaseModel):
    code: str = Field(min_length=1, max_length=256)
    store_slug: str | None = Field(default=None, max_length=120)


class ProfileName(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    store_slug: str | None = Field(default=None, max_length=120)

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        if not value.isprintable() or not any(character.isalpha() for character in value):
            raise ValueError("请输入真实姓名。")
        return value


def hash_token(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def create_session(connection: Connection, user_id: UUID, channel: str) -> str:
    token = token_urlsafe(32)
    lifetime = 24 if channel == "mini_program" else 8
    connection.execute(text("""
        INSERT INTO sessions (token_hash, user_id, channel, expires_at)
        VALUES (:hash, :user, :channel, now() + :hours * interval '1 hour')
    """), {"hash": hash_token(token), "user": user_id, "channel": channel, "hours": lifetime})
    return token


def current_session(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> Session:
    token = credentials.credentials if credentials else request.cookies.get(MANAGER_COOKIE)
    if not token or len(token) > 128:
        raise HTTPException(401, "请先登录。")
    token_hash = hash_token(token)
    channel = "mini_program" if credentials else "manager"
    with get_engine().connect() as connection:
        user_id = connection.scalar(text("""
            SELECT user_id FROM sessions
            WHERE token_hash = :hash AND channel = :channel AND expires_at > now()
        """), {"hash": token_hash, "channel": channel})
    if user_id is None:
        raise HTTPException(401, "登录已失效，请重新登录。")
    return Session(user_id, channel, token_hash)


def get_profile(connection: Connection, user_id: UUID) -> dict:
    user = connection.execute(text(
        "SELECT id, display_name AS name, real_name IS NULL AS needs_name FROM users WHERE id = :id"
    ), {"id": user_id}).mappings().one()
    memberships = connection.execute(text("""
        SELECT store_memberships.store_id, stores.slug, store_memberships.role
        FROM store_memberships JOIN stores ON stores.id = store_memberships.store_id
        WHERE user_id = :user ORDER BY stores.slug
    """), {"user": user_id}).mappings().all()
    return {**user, "memberships": [dict(row) for row in memberships]}


def enroll_store_customer(connection: Connection, slug: str | None, user_id: UUID) -> None:
    if slug:
        connection.execute(text("""
            INSERT INTO store_customers (store_id, user_id)
            SELECT id, :user FROM stores WHERE slug = :slug
            ON CONFLICT (store_id, user_id) DO NOTHING
        """), {"slug": slug, "user": user_id})


def verified_wechat_identity(code: str) -> tuple[str, str]:
    app_id, secret = environ.get("WECHAT_APP_ID"), environ.get("WECHAT_APP_SECRET")
    if not app_id or not secret:
        raise HTTPException(503, "微信登录暂未配置。")
    try:
        response = httpx.get("https://api.weixin.qq.com/sns/jscode2session", params={
            "appid": app_id, "secret": secret, "js_code": code, "grant_type": "authorization_code",
        }, timeout=5)
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "暂时无法连接微信，请重试。") from None
    if not isinstance(data, dict):
        raise HTTPException(502, "微信登录响应异常。")
    if data.get("errcode"):
        raise HTTPException(401, "微信登录凭证无效，请重试。")
    open_id = data.get("openid")
    if not isinstance(open_id, str) or not open_id:
        raise HTTPException(502, "微信登录响应异常。")
    return app_id, open_id


@router.post("/wechat")
def wechat_login(body: WechatLogin) -> dict:
    app_id, open_id = verified_wechat_identity(body.code)
    identity = {"namespace": app_id, "subject": open_id}
    with get_engine().begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                           {"key": f"wechat:{app_id}:{open_id}"})
        user_id = connection.scalar(text("""
            SELECT user_id FROM login_identities
            WHERE provider = 'wechat' AND namespace = :namespace AND subject = :subject
        """), identity)
        if user_id is None:
            user_id = connection.scalar(text("INSERT INTO users DEFAULT VALUES RETURNING id"))
            connection.execute(text("""
                INSERT INTO login_identities (provider, namespace, subject, user_id)
                VALUES ('wechat', :namespace, :subject, :user)
            """), {**identity, "user": user_id})
        profile = get_profile(connection, user_id)
        if not profile["needs_name"]:
            enroll_store_customer(connection, body.store_slug, user_id)
        return {"token": create_session(connection, user_id, "mini_program"), "profile": profile}


@router.get("/me")
def me(session: Session = Depends(current_session)) -> dict:
    with get_engine().connect() as connection:
        return get_profile(connection, session.user_id)


@router.post("/me/name")
def update_name(body: ProfileName, session: Session = Depends(current_session)) -> dict:
    with get_engine().begin() as connection:
        connection.execute(text("""
            UPDATE users SET real_name = :name, display_name = :name WHERE id = :id
        """), {"name": body.name, "id": session.user_id})
        if session.channel == "mini_program":
            enroll_store_customer(connection, body.store_slug, session.user_id)
        return get_profile(connection, session.user_id)


@router.post("/logout", status_code=204)
def logout(session: Session = Depends(current_session)) -> Response:
    with get_engine().begin() as connection:
        connection.execute(text("DELETE FROM sessions WHERE token_hash = :hash"), {"hash": session.token_hash})
    response = Response(status_code=204)
    if session.channel == "manager":
        response.delete_cookie(MANAGER_COOKIE)
    return response
