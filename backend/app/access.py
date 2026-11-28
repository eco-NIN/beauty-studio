from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.auth import Session, current_session
from app.database import get_engine

router = APIRouter(prefix="/api/manage/stores/{store_id}", tags=["store management"])


def require_store_role(connection: Connection, store_id: UUID, user_id: UUID, *, owner_only: bool = False) -> str:
    role = connection.scalar(text("""
        SELECT role FROM store_memberships WHERE store_id = :store AND user_id = :user FOR SHARE
    """), {"store": store_id, "user": user_id})
    if role is None or (owner_only and role != "owner"):
        raise HTTPException(403, "当前账号没有此门店的操作权限。")
    return role


class AccountRole(BaseModel):
    role: Literal["owner", "staff", "customer"]


STORE_ACCOUNTS = """
    SELECT user_id FROM store_customers WHERE store_id = :store
    UNION
    SELECT user_id FROM store_memberships WHERE store_id = :store
"""


@router.get("/accounts")
def list_accounts(store_id: UUID, session: Session = Depends(current_session)) -> list[dict]:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        rows = connection.execute(text(f"""
            SELECT u.id, u.display_name AS name, COALESCE(m.role, 'customer') AS role
            FROM ({STORE_ACCOUNTS}) a JOIN users u ON u.id = a.user_id
            LEFT JOIN store_memberships m ON m.user_id = u.id AND m.store_id = :store
            ORDER BY CASE m.role WHEN 'owner' THEN 0 WHEN 'staff' THEN 1 ELSE 2 END,
                     u.display_name, u.id
        """), {"store": store_id}).mappings().all()
        return [dict(row) for row in rows]


@router.put("/accounts/{user_id}/role", status_code=204)
def update_account_role(
    store_id: UUID, user_id: UUID, body: AccountRole, session: Session = Depends(current_session),
) -> Response:
    with get_engine().begin() as connection:
        # Serialize changes within a store before checking the acting owner's role.
        params = {"store": store_id, "user": user_id}
        connection.execute(text("SELECT id FROM stores WHERE id = :store FOR NO KEY UPDATE"), params)
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        if user_id == session.user_id:
            if body.role != "owner":
                raise HTTPException(409, "不能修改当前登录店主的角色。")
            return Response(status_code=204)
        if connection.scalar(text(f"""
            SELECT user_id FROM ({STORE_ACCOUNTS}) accounts WHERE user_id = :user
        """), params) is None:
            raise HTTPException(404, "此账号尚未关联到本门店。")

        if body.role == "customer":
            connection.execute(text("""
                INSERT INTO store_customers (store_id, user_id) VALUES (:store, :user)
                ON CONFLICT DO NOTHING
            """), params)
            connection.execute(text("""
                DELETE FROM store_memberships WHERE store_id = :store AND user_id = :user
            """), params)
        else:
            connection.execute(text("""
                INSERT INTO store_memberships (store_id, user_id, role) VALUES (:store, :user, :role)
                ON CONFLICT (store_id, user_id) DO UPDATE SET role = EXCLUDED.role
            """), {**params, "role": body.role})
    return Response(status_code=204)


@router.get("/staff")
def list_staff(store_id: UUID, session: Session = Depends(current_session)) -> list[dict]:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        rows = connection.execute(text("""
            SELECT users.id, users.display_name AS name
            FROM store_memberships JOIN users ON users.id = store_memberships.user_id
            WHERE store_id = :store AND role = 'staff' ORDER BY users.display_name, users.id
        """), {"store": store_id}).mappings().all()
        return [dict(row) for row in rows]


@router.put("/staff/{user_id}", status_code=204)
def grant_staff(store_id: UUID, user_id: UUID, session: Session = Depends(current_session)) -> Response:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        if connection.scalar(text("SELECT id FROM users WHERE id = :user"), {"user": user_id}) is None:
            raise HTTPException(404, "该账号尚未注册。")
        connection.execute(text("""
            INSERT INTO store_memberships (store_id, user_id, role)
            VALUES (:store, :user, 'staff') ON CONFLICT (store_id, user_id) DO NOTHING
        """), {"store": store_id, "user": user_id})
    return Response(status_code=204)


@router.delete("/staff/{user_id}", status_code=204)
def revoke_staff(store_id: UUID, user_id: UUID, session: Session = Depends(current_session)) -> Response:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        connection.execute(text("""
            DELETE FROM store_memberships WHERE store_id = :store AND user_id = :user AND role = 'staff'
        """), {"store": store_id, "user": user_id})
    return Response(status_code=204)
