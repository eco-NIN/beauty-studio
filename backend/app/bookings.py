from datetime import date, datetime
from json import dumps
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.access import require_store_role
from app.auth import Session, current_session, enroll_store_customer
from app.catalog import MANAGE, STORE, day_bounds, find_store
from app.database import get_engine

router = APIRouter(tags=["bookings"])
SELECT_BOOKINGS = """
    SELECT b.id, b.service_id, b.service_name, b.price_cents, b.duration_minutes,
           b.slot_id, s.starts_at, s.ends_at, b.status, b.note, b.updated_at,
           st.name AS store_name, st.timezone
    FROM bookings b JOIN store_slots s ON s.id = b.slot_id JOIN stores st ON st.id = b.store_id
"""


class BookingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID
    service_id: UUID
    slot_id: UUID
    note: str = Field(default="", max_length=200)


class BookingMove(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID
    slot_id: UUID
    note: str = Field(default="", max_length=200)


def serialize(row) -> dict:
    data = dict(row)
    zone = ZoneInfo(data.pop("timezone"))
    for key in ("starts_at", "ends_at"):
        data[key] = data[key].astimezone(zone).isoformat()
    data["updated_at"] = data["updated_at"].isoformat()
    for key in ("id", "service_id", "slot_id"):
        data[key] = str(data[key])
    return data


def booking_result(connection: Connection, booking_id: UUID) -> dict:
    row = connection.execute(text(SELECT_BOOKINGS + " WHERE b.id = :id"),
                             {"id": booking_id}).mappings().one()
    return serialize(row)


def locked_booking(connection: Connection, booking_id: UUID, store_id: UUID, user_id: UUID | None = None):
    params = {"id": booking_id, "store": store_id, "user": user_id}
    sql = "SELECT id, slot_id, status FROM bookings WHERE id = :id AND store_id = :store"
    if user_id is not None:
        sql += " AND user_id = :user"
    row = connection.execute(text(sql + " FOR UPDATE"), params).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, "预约不存在。")
    return row


def lock_slots(connection: Connection, store_id: UUID, old_id: UUID, target_id: UUID):
    rows = connection.execute(text("""
        SELECT id, starts_at, is_open, capacity FROM store_slots
        WHERE store_id = :store AND id IN (:source, :target) ORDER BY id FOR UPDATE
    """), {"store": store_id, "source": old_id, "target": target_id}).mappings().all()
    slots = {row["id"]: row for row in rows}
    if old_id not in slots or target_id not in slots:
        raise HTTPException(404, "门店时段不存在。")
    return slots


def require_capacity(connection: Connection, slot, now: datetime, exclude: UUID | None = None) -> None:
    if not slot["is_open"] or slot["starts_at"] <= now:
        raise HTTPException(409, "该时段已停止预约，请重新选择。")
    sql = "SELECT count(*) FROM bookings WHERE slot_id = :slot AND status <> 'cancelled'"
    if exclude is not None:
        sql += " AND id <> :exclude"
    count = connection.scalar(text(sql), {"slot": slot["id"], "exclude": exclude})
    if count >= slot["capacity"]:
        raise HTTPException(409, "这个时段已约满，请重新选择。")


def db_time(connection: Connection) -> datetime:
    return connection.scalar(text("SELECT clock_timestamp()"))


def previous_request(connection: Connection, user_id: UUID, request_id: UUID, payload: dict) -> dict | None:
    params = {"user": user_id, "request": request_id, "payload": dumps(payload)}
    inserted = connection.scalar(text("""
        INSERT INTO booking_requests (user_id, request_id, payload)
        VALUES (:user, :request, CAST(:payload AS jsonb))
        ON CONFLICT (user_id, request_id) DO NOTHING RETURNING request_id
    """), params)
    if inserted:
        return None
    row = connection.execute(text("""
        SELECT payload, response FROM booking_requests WHERE user_id = :user AND request_id = :request
    """), params).mappings().one()
    if row["payload"] != payload:
        raise HTTPException(409, "提交凭证已用于其他预约操作，请重试。")
    return row["response"]


def remember_request(connection: Connection, user_id: UUID, request_id: UUID, result: dict) -> dict:
    connection.execute(text("""
        UPDATE booking_requests SET response = CAST(:result AS jsonb)
        WHERE user_id = :user AND request_id = :request
    """), {"user": user_id, "request": request_id, "result": dumps(result)})
    return result


@router.post(STORE + "/bookings", status_code=201)
def create_booking(slug: str, body: BookingCreate, session: Session = Depends(current_session)) -> dict:
    with get_engine().begin() as connection:
        store = find_store(connection, slug)
        payload = {"store": slug, "action": "create", **body.model_dump(mode="json")}
        previous = previous_request(connection, session.user_id, body.request_id, payload)
        if previous is not None:
            return previous
        service = connection.execute(text("""
            SELECT id, name, price_cents, duration_minutes FROM services
            WHERE store_id = :store AND id = :service AND active FOR SHARE
        """), {"store": store["id"], "service": body.service_id}).mappings().one_or_none()
        if service is None:
            raise HTTPException(409, "该项目目前不可预约。")
        slots = lock_slots(connection, store["id"], body.slot_id, body.slot_id)
        require_capacity(connection, slots[body.slot_id], db_time(connection))
        booking_id = connection.scalar(text("""
            INSERT INTO bookings (store_id, user_id, service_id, slot_id, service_name,
                                 price_cents, duration_minutes, note)
            VALUES (:store, :user, :id, :slot, :name, :price_cents, :duration_minutes, :note)
            RETURNING id
        """), {**service, "store": store["id"], "user": session.user_id,
               "slot": body.slot_id, "note": body.note})
        enroll_store_customer(connection, slug, session.user_id)
        return remember_request(connection, session.user_id, body.request_id, booking_result(connection, booking_id))


@router.get(STORE + "/bookings")
def my_bookings(slug: str, session: Session = Depends(current_session)) -> list[dict]:
    with get_engine().connect() as connection:
        store = find_store(connection, slug)
        rows = connection.execute(text(SELECT_BOOKINGS + """
            WHERE b.store_id = :store AND b.user_id = :user ORDER BY b.updated_at DESC, b.id
        """), {"store": store["id"], "user": session.user_id}).mappings().all()
        return [serialize(row) for row in rows]


@router.get(STORE + "/bookings/{booking_id}")
def my_booking(slug: str, booking_id: UUID, session: Session = Depends(current_session)) -> dict:
    with get_engine().connect() as connection:
        store = find_store(connection, slug)
        row = connection.execute(text(SELECT_BOOKINGS + """
            WHERE b.id = :id AND b.store_id = :store AND b.user_id = :user
        """), {"id": booking_id, "store": store["id"], "user": session.user_id}).mappings().one_or_none()
        if row is None:
            raise HTTPException(404, "预约不存在。")
        return serialize(row)


@router.post(STORE + "/bookings/{booking_id}/move")
def move_booking(slug: str, booking_id: UUID, body: BookingMove,
                 session: Session = Depends(current_session)) -> dict:
    with get_engine().begin() as connection:
        store = find_store(connection, slug)
        payload = {"store": slug, "action": "move", "booking_id": str(booking_id), **body.model_dump(mode="json")}
        previous = previous_request(connection, session.user_id, body.request_id, payload)
        if previous is not None:
            return previous
        booking = locked_booking(connection, booking_id, store["id"], session.user_id)
        slots = lock_slots(connection, store["id"], booking["slot_id"], body.slot_id)
        now = db_time(connection)
        if booking["status"] != "scheduled" or slots[booking["slot_id"]]["starts_at"] <= now:
            raise HTTPException(409, "此预约已无法改约。")
        if body.slot_id != booking["slot_id"]:
            require_capacity(connection, slots[body.slot_id], now, exclude=booking_id)
        connection.execute(text("""
            UPDATE bookings SET slot_id = :slot, note = :note, updated_at = clock_timestamp() WHERE id = :id
        """), {"id": booking_id, "slot": body.slot_id, "note": body.note})
        return remember_request(connection, session.user_id, body.request_id, booking_result(connection, booking_id))


@router.post(STORE + "/bookings/{booking_id}/cancel")
def cancel_booking(slug: str, booking_id: UUID, session: Session = Depends(current_session)) -> dict:
    with get_engine().begin() as connection:
        store = find_store(connection, slug)
        booking = locked_booking(connection, booking_id, store["id"], session.user_id)
        if booking["status"] == "cancelled":
            return booking_result(connection, booking_id)
        if booking["status"] != "scheduled":
            raise HTTPException(409, "此预约已无法取消。")
        slots = lock_slots(connection, store["id"], booking["slot_id"], booking["slot_id"])
        if slots[booking["slot_id"]]["starts_at"] <= db_time(connection):
            raise HTTPException(409, "时段已开始，请联系门店。")
        connection.execute(text("""
            UPDATE bookings SET status = 'cancelled', updated_at = clock_timestamp() WHERE id = :id
        """), {"id": booking_id})
        return booking_result(connection, booking_id)


@router.get(MANAGE + "/bookings")
def managed_bookings(store_id: UUID, first: date, last: date,
                     session: Session = Depends(current_session)) -> list[dict]:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id)
        zone = ZoneInfo(connection.scalar(text("SELECT timezone FROM stores WHERE id = :store"), {"store": store_id}))
        query = SELECT_BOOKINGS.replace("SELECT b.id", "SELECT u.display_name AS customer_name, b.user_id AS customer_id, b.id", 1)
        rows = connection.execute(text(query + """
            JOIN users u ON u.id = b.user_id
            WHERE b.store_id = :store AND s.starts_at >= :first AND s.starts_at < :end
            ORDER BY s.starts_at, b.updated_at DESC, b.id
        """), {"store": store_id, **day_bounds(first, last, zone)}).mappings().all()
        return [{**serialize(row), "customer_id": str(row["customer_id"])} for row in rows]


@router.get(MANAGE + "/customers")
def store_customers(store_id: UUID, session: Session = Depends(current_session)) -> list[dict]:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        rows = connection.execute(text("""
            SELECT u.id, u.display_name AS name, c.joined_at,
                   count(b.id) AS booking_count, max(s.starts_at) AS latest_booking
            FROM store_customers c JOIN users u ON u.id = c.user_id
            LEFT JOIN bookings b ON b.store_id = c.store_id AND b.user_id = c.user_id
            LEFT JOIN store_slots s ON s.id = b.slot_id
            WHERE c.store_id = :store AND NOT EXISTS (
                SELECT 1 FROM store_memberships m WHERE m.store_id = c.store_id AND m.user_id = c.user_id
            )
            GROUP BY u.id, c.joined_at ORDER BY c.joined_at DESC, u.id
        """), {"store": store_id}).mappings().all()
        zone = ZoneInfo(connection.scalar(text("SELECT timezone FROM stores WHERE id = :store"), {"store": store_id}))
        return [{**row, "joined_at": row["joined_at"].astimezone(zone),
                 "latest_booking": row["latest_booking"].astimezone(zone) if row["latest_booking"] else None}
                for row in rows]


@router.get(MANAGE + "/customers/{customer_id}/bookings")
def customer_bookings(store_id: UUID, customer_id: UUID, session: Session = Depends(current_session)) -> list[dict]:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        customer = connection.scalar(text("""
            SELECT user_id FROM store_customers WHERE store_id = :store AND user_id = :user
        """), {"store": store_id, "user": customer_id})
        if customer is None:
            raise HTTPException(404, "顾客不在此门店。")
        rows = connection.execute(text(SELECT_BOOKINGS + """
            WHERE b.store_id = :store AND b.user_id = :user
            ORDER BY s.starts_at DESC, b.id LIMIT 50
        """), {"store": store_id, "user": customer_id}).mappings().all()
        return [serialize(row) for row in rows]


@router.post(MANAGE + "/bookings/{booking_id}/complete")
def complete_booking(store_id: UUID, booking_id: UUID, session: Session = Depends(current_session)) -> dict:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id)
        booking = locked_booking(connection, booking_id, store_id)
        if booking["status"] == "cancelled":
            raise HTTPException(409, "已取消的预约无法标记为完成。")
        if booking["status"] == "scheduled":
            connection.execute(text("""
                UPDATE bookings SET status = 'completed', updated_at = clock_timestamp() WHERE id = :id
            """), {"id": booking_id})
        return booking_result(connection, booking_id)
