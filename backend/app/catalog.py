from datetime import date, datetime, time, timedelta
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.access import require_store_role
from app.auth import Session, current_session
from app.database import get_engine
from app.schedule import arrival_time, record_schedule_event

router = APIRouter(tags=["catalog and availability"])
STORE = "/api/stores/{slug}"
MANAGE = "/api/manage/stores/{store_id}"
SERVICE_COLUMNS = ("id, name, description, cover, price_cents, duration_minutes, active, "
                   "steps, step_images, featured_enabled, featured_title, featured_description, featured_image")


class ServiceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    description: str = Field(default="", max_length=2000)
    cover: str = Field(default="", max_length=500)
    price_cents: int = Field(ge=0, le=2_147_483_647)
    duration_minutes: int = Field(gt=0, le=1440)
    active: bool = True
    steps: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]] = Field(
        default_factory=list, max_length=12
    )
    featured_title: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = ""
    featured_description: str = Field(default="", max_length=200)
    featured_image: str = Field(default="", max_length=500)
    featured_enabled: bool | None = None
    step_images: list[Annotated[str, StringConstraints(max_length=500)]] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def match_step_images(self):
        if self.step_images and len(self.step_images) != len(self.steps):
            raise ValueError("服务步骤和图片数量不一致。")
        if self.featured_enabled is None:
            self.featured_enabled = bool(self.featured_title)
        return self


class SlotBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dates: list[date] = Field(min_length=1, max_length=31)
    starts_at: time
    ends_at: time
    capacity: int = Field(gt=0, le=1000)


class SlotUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    capacity: int = Field(gt=0, le=1000)
    is_open: bool


def find_store(connection: Connection, slug: str):
    store = connection.execute(text(
        "SELECT id, slug, name, timezone FROM stores WHERE slug = :slug"
    ), {"slug": slug}).mappings().one_or_none()
    if store is None:
        raise HTTPException(404, "门店不存在。")
    return store


def day_bounds(first: date, last: date, zone: ZoneInfo) -> dict[str, datetime]:
    if last < first or (last - first).days > 30 or last >= date.max:
        raise HTTPException(422, "请选择不超过 31 天的日期范围。")
    return {
        "first": datetime.combine(first, time.min, zone),
        "end": datetime.combine(last + timedelta(days=1), time.min, zone),
    }


def slot_rows(connection: Connection, store, first: date, last: date) -> list[dict]:
    zone = ZoneInfo(store["timezone"])
    rows = connection.execute(text("""
        SELECT s.id, s.starts_at, s.ends_at, s.capacity, s.is_open,
            (SELECT count(*) FROM bookings b WHERE b.slot_id = s.id AND b.status = 'scheduled') AS booked,
            s.starts_at > now() AS upcoming, s.ends_at <= now() AS ended
        FROM store_slots s
        WHERE s.store_id = :store AND s.starts_at >= :first AND s.starts_at < :end
        ORDER BY s.starts_at
    """), {"store": store["id"], **day_bounds(first, last, zone)}).mappings().all()
    return [{**row, "starts_at": row["starts_at"].astimezone(zone),
             "ends_at": row["ends_at"].astimezone(zone)} for row in rows]


@router.get(STORE)
def store_details(slug: str) -> dict:
    with get_engine().connect() as connection:
        store = find_store(connection, slug)
        return {**store, "today": datetime.now(ZoneInfo(store["timezone"])).date()}


@router.get(STORE + "/services")
def public_services(slug: str) -> list[dict]:
    with get_engine().connect() as connection:
        store = find_store(connection, slug)
        rows = connection.execute(text(
            f"SELECT {SERVICE_COLUMNS} FROM services WHERE store_id = :store AND active ORDER BY name, id"
        ), {"store": store["id"]}).mappings().all()
        return [dict(row) for row in rows]


@router.get(STORE + "/slots")
def public_slots(slug: str, first: date, last: date, service_id: UUID | None = None) -> list[dict]:
    with get_engine().connect() as connection:
        store = find_store(connection, slug)
        duration = 0
        if service_id is not None:
            duration = connection.scalar(text("""
                SELECT duration_minutes FROM services WHERE store_id = :store AND id = :service
            """), {"store": store["id"], "service": service_id})
            if duration is None:
                raise HTTPException(404, "该项目目前不可预约。")
        now = connection.scalar(text("SELECT now()"))
        result = []
        for row in slot_rows(connection, store, first, last):
            in_progress = not row["upcoming"] and not row["ended"]
            fits = arrival_time(row["starts_at"], now) + timedelta(minutes=duration) <= row["ends_at"]
            accepting = row["is_open"] and not row["ended"] and fits
            remaining = max(0, row["capacity"] - row["booked"]) if accepting else 0
            result.append({
                "id": row["id"], "starts_at": row["starts_at"], "ends_at": row["ends_at"],
                "status": ("available" if remaining else "full") if accepting else "closed",
                "remaining": remaining, "in_progress": in_progress,
                "closed_reason": "时间不足" if row["is_open"] and not row["ended"] and not fits else None,
            })
        return result


@router.get(MANAGE + "/services")
def managed_services(store_id: UUID, session: Session = Depends(current_session)) -> list[dict]:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id)
        rows = connection.execute(text(
            f"SELECT {SERVICE_COLUMNS} FROM services WHERE store_id = :store ORDER BY name, id"
        ), {"store": store_id}).mappings().all()
        return [dict(row) for row in rows]


@router.post(MANAGE + "/services", status_code=201)
def create_service(store_id: UUID, body: ServiceInput, session: Session = Depends(current_session)) -> dict:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        row = connection.execute(text(f"""
            INSERT INTO services (store_id, name, description, cover, price_cents, duration_minutes, active,
                                  steps, step_images, featured_enabled, featured_title, featured_description, featured_image)
            VALUES (:store, :name, :description, :cover, :price_cents, :duration_minutes, :active,
                    :steps, :step_images, :featured_enabled, :featured_title, :featured_description, :featured_image)
            RETURNING {SERVICE_COLUMNS}
        """), {"store": store_id, **body.model_dump()}).mappings().one()
        return dict(row)


@router.put(MANAGE + "/services/{service_id}")
def update_service(store_id: UUID, service_id: UUID, body: ServiceInput,
                   session: Session = Depends(current_session)) -> dict:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        row = connection.execute(text(f"""
            UPDATE services SET name = :name, description = :description, cover = :cover,
                price_cents = :price_cents, duration_minutes = :duration_minutes, active = :active,
                steps = :steps, step_images = :step_images, featured_enabled = :featured_enabled,
                featured_title = :featured_title, featured_description = :featured_description,
                featured_image = :featured_image
            WHERE store_id = :store AND id = :id RETURNING {SERVICE_COLUMNS}
        """), {"store": store_id, "id": service_id, **body.model_dump()}).mappings().one_or_none()
        if row is None:
            raise HTTPException(404, "门店项目不存在。")
        return dict(row)


@router.get(MANAGE + "/slots")
def managed_slots(store_id: UUID, first: date, last: date,
                  session: Session = Depends(current_session)) -> list[dict]:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id)
        store = connection.execute(text("SELECT id, timezone FROM stores WHERE id = :store"),
                                   {"store": store_id}).mappings().one()
        return slot_rows(connection, store, first, last)


@router.post(MANAGE + "/slots", status_code=201)
def create_slots(store_id: UUID, body: SlotBatch, session: Session = Depends(current_session)) -> dict:
    if body.starts_at.tzinfo is not None or body.ends_at.tzinfo is not None or body.ends_at <= body.starts_at:
        raise HTTPException(422, "请输入同一天内的门店起止时间。")
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        timezone = connection.scalar(text("SELECT timezone FROM stores WHERE id = :store FOR UPDATE"),
                                     {"store": store_id})
        zone = ZoneInfo(timezone)
        now = connection.scalar(text("SELECT clock_timestamp()"))
        created = []
        for day in sorted(set(body.dates)):
            start = datetime.combine(day, body.starts_at, zone)
            end = datetime.combine(day, body.ends_at, zone)
            if start <= now:
                raise HTTPException(422, "只能开放尚未开始的时段。")
            params = {"store": store_id, "start": start, "end": end, "capacity": body.capacity}
            if connection.scalar(text("""
                SELECT 1 FROM store_slots WHERE store_id = :store AND starts_at < :end AND ends_at > :start LIMIT 1
            """), params):
                raise HTTPException(409, f"{day.isoformat()} 的时段与现有设置重叠。")
            slot_id = connection.scalar(text("""
                INSERT INTO store_slots (store_id, starts_at, ends_at, capacity)
                VALUES (:store, :start, :end, :capacity) RETURNING id
            """), params)
            created.append(slot_id)
            record_schedule_event(connection, store_id, session.user_id, slot_id, "slot_created",
                                  {"starts_at": start, "ends_at": end, "capacity": body.capacity})
        return {"ids": created}


@router.put(MANAGE + "/slots/{slot_id}")
def update_slot(store_id: UUID, slot_id: UUID, body: SlotUpdate,
                session: Session = Depends(current_session)) -> dict:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id, owner_only=True)
        params = {"store": store_id, "id": slot_id, **body.model_dump()}
        slot = connection.execute(text("""
            SELECT id, capacity, is_open, starts_at, ends_at FROM store_slots
            WHERE store_id = :store AND id = :id FOR UPDATE
        """), params).mappings().one_or_none()
        if slot is None:
            raise HTTPException(404, "门店时段不存在。")
        now = connection.scalar(text("SELECT clock_timestamp()"))
        if slot["ends_at"] <= now:
            raise HTTPException(409, "该时段已结束。")
        booked = connection.scalar(text("""
            SELECT count(*) FROM bookings WHERE slot_id = :id AND status = 'scheduled'
        """), params)
        if body.capacity < booked:
            raise HTTPException(409, "接待上限不能低于已有预约数。")
        connection.execute(text("""
            UPDATE store_slots SET capacity = :capacity, is_open = :is_open WHERE id = :id
        """), params)
        before = {"capacity": slot["capacity"], "is_open": slot["is_open"]}
        if before != body.model_dump():
            record_schedule_event(connection, store_id, session.user_id, slot_id, "slot_updated",
                                  {"before": before, "after": body.model_dump()})
        return {"id": slot_id, **body.model_dump()}


@router.get(MANAGE + "/schedule-history/{subject_id}")
def schedule_history(store_id: UUID, subject_id: UUID, session: Session = Depends(current_session)) -> list[dict]:
    with get_engine().begin() as connection:
        require_store_role(connection, store_id, session.user_id)
        rows = connection.execute(text("""
            SELECT e.action, e.reason, e.details, e.created_at, u.display_name AS actor
            FROM schedule_events e JOIN users u ON u.id = e.actor_id
            WHERE e.store_id = :store AND e.subject_id = :subject ORDER BY e.id DESC
        """), {"store": store_id, "subject": subject_id}).mappings().all()
        return [dict(row) for row in rows]
