"""The weekly (or daily) pulse: when each workspace's next measurement is due.

    next_run(cadence, weekday, hour_utc, after) -> datetime     (pure)
    claim_due(conn) -> list[DueSchedule]                        (atomic, across workspaces)

Claiming moves next_run_at forward in the same statement that selects the row, with
FOR UPDATE SKIP LOCKED, so two API instances never start the same pulse twice.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal

import psycopg
from pydantic import BaseModel, Field

Cadence = Literal["daily", "weekly"]


class ScheduleInput(BaseModel):
    cadence: Cadence = "weekly"
    weekday: int = Field(default=0, ge=0, le=6)  # 0 = Monday
    hour_utc: int = Field(default=3, ge=0, le=23)
    panel_version: str = Field(default="v0", max_length=20)
    providers: list[str] | None = None  # None = every engine with a key
    repeats: int = Field(default=1, ge=1, le=5)
    enabled: bool = True


class DueSchedule(BaseModel):
    schedule_id: str
    workspace_id: str
    panel_version: str
    providers: list[str] | None
    repeats: int


def next_run(cadence: Cadence, weekday: int, hour_utc: int, after: datetime) -> datetime:
    """The first slot strictly after `after` (UTC)."""
    after = after.astimezone(UTC)
    slot = after.replace(hour=hour_utc, minute=0, second=0, microsecond=0)
    if cadence == "daily":
        return slot if slot > after else slot + timedelta(days=1)
    slot += timedelta(days=(weekday - slot.weekday()) % 7)
    return slot if slot > after else slot + timedelta(days=7)


def get_schedule(conn: psycopg.Connection) -> dict | None:
    cur = conn.execute(
        """
        SELECT schedule_id::text, cadence, weekday, hour_utc, panel_version, providers, repeats,
               enabled, next_run_at, last_run_at, last_status, last_error, updated_by, updated_at
        FROM schedules LIMIT 1
        """
    )
    row = cur.fetchone()
    if not row:
        return None
    return dict(zip([d.name for d in cur.description], row, strict=True))


def save_schedule(conn: psycopg.Connection, inp: ScheduleInput, who: str,
                  now: datetime | None = None) -> dict:  # fmt: skip
    nxt = next_run(inp.cadence, inp.weekday, inp.hour_utc, now or datetime.now(UTC))
    conn.execute(
        """
        INSERT INTO schedules (cadence, weekday, hour_utc, panel_version, providers, repeats,
                               enabled, next_run_at, updated_by)
        VALUES (%(cadence)s, %(weekday)s, %(hour_utc)s, %(panel_version)s, %(providers)s,
                %(repeats)s, %(enabled)s, %(next)s, %(who)s)
        ON CONFLICT (workspace_id) DO UPDATE
        SET cadence = EXCLUDED.cadence, weekday = EXCLUDED.weekday,
            hour_utc = EXCLUDED.hour_utc, panel_version = EXCLUDED.panel_version,
            providers = EXCLUDED.providers, repeats = EXCLUDED.repeats,
            enabled = EXCLUDED.enabled, next_run_at = EXCLUDED.next_run_at,
            updated_by = EXCLUDED.updated_by, updated_at = now()
        """,
        {**inp.model_dump(), "next": nxt, "who": who},
    )
    conn.commit()
    return get_schedule(conn) or {}


def claim_due(conn: psycopg.Connection, now: datetime | None = None,
              limit: int = 5) -> list[DueSchedule]:  # fmt: skip
    """Due schedules of every workspace, each moved to its next slot as it is claimed.
    Needs an unscoped connection (the scheduler works across workspaces)."""
    now = now or datetime.now(UTC)
    rows = conn.execute(
        """
        WITH due AS (
            SELECT schedule_id FROM schedules
            WHERE enabled AND next_run_at <= %(now)s
            ORDER BY next_run_at
            FOR UPDATE SKIP LOCKED
            LIMIT %(limit)s
        )
        UPDATE schedules s SET last_run_at = %(now)s, last_status = 'running', last_error = NULL
        FROM due WHERE s.schedule_id = due.schedule_id
        RETURNING s.schedule_id::text, s.workspace_id::text, s.panel_version, s.providers,
                  s.repeats, s.cadence, s.weekday, s.hour_utc
        """,
        {"now": now, "limit": limit},
    ).fetchall()
    out = []
    for sid, ws, panel, providers, repeats, cadence, weekday, hour in rows:
        conn.execute(
            "UPDATE schedules SET next_run_at = %s WHERE schedule_id = %s",
            (next_run(cadence, weekday, hour, now), sid),
        )
        out.append(DueSchedule(schedule_id=sid, workspace_id=ws, panel_version=panel,
                               providers=providers, repeats=repeats))  # fmt: skip
    conn.commit()
    return out


def finish(conn: psycopg.Connection, schedule_id: str, status: str, error: str | None) -> None:
    conn.execute(
        "UPDATE schedules SET last_status = %s, last_error = %s WHERE schedule_id = %s",
        (status, error, schedule_id),
    )
    conn.commit()


def list_pulses(conn: psycopg.Connection, limit: int = 20) -> list[dict]:
    cur = conn.execute(
        """
        SELECT pulse_id::text, schedule_id::text, run_ids::text[], report_ids::text[], summary,
               status, error, created_at
        FROM pulse_reports ORDER BY created_at DESC LIMIT %s
        """,
        (limit,),
    )
    cols = [d.name for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]
