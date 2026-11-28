from datetime import datetime, timedelta
from json import dumps
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

ARRIVAL_BUFFER = timedelta(minutes=15)


def arrival_time(starts_at: datetime, now: datetime) -> datetime:
    return now + ARRIVAL_BUFFER if starts_at <= now else starts_at


def record_schedule_event(
    connection: Connection, store_id: UUID, actor_id: UUID, subject_id: UUID,
    action: str, details: dict, reason: str = "",
) -> None:
    connection.execute(text("""
        INSERT INTO schedule_events (store_id, actor_id, subject_id, action, reason, details)
        VALUES (:store, :actor, :subject, :action, :reason, CAST(:details AS jsonb))
    """), {"store": store_id, "actor": actor_id, "subject": subject_id,
           "action": action, "reason": reason, "details": dumps(details, default=str)})
