"""Outbound webhooks: push events to a CRM (Salesforce, HubSpot, Zoho), Slack, Zapier or any
HTTPS endpoint the workspace owner registers.

Each delivery is a JSON POST signed with HMAC-SHA256 over the raw body:

    X-BTSB-Event: insights.ready
    X-BTSB-Signature: sha256=<hex digest of the body, keyed with the webhook's secret>

Payloads carry summaries and ids, never raw AI answers or secrets. Delivery failures are
logged and recorded; they never fail the work that triggered them.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
from datetime import UTC, datetime
from typing import Any

import httpx
import psycopg
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from src.integrations.http import USER_AGENT, Resolver, _resolve, check_url, safe_request

logger = logging.getLogger(__name__)

EVENTS = {
    "insights.ready": "A round was analysed: headline numbers and top findings",
    "pulse.completed": "The scheduled pulse finished: rounds run and the headline",
    "gap.found": "A new high-priority gap where a competitor is ahead",
    "webhook.test": "A test delivery sent from the dashboard",
}


class WebhookInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=8, max_length=2000)
    events: list[str] = Field(min_length=1)


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def envelope(event: str, workspace_id: str | None, data: dict[str, Any]) -> dict[str, Any]:
    return {"event": event, "workspace_id": workspace_id,
            "sent_at": datetime.now(UTC).isoformat(), "data": data}  # fmt: skip


def create(conn: psycopg.Connection, inp: WebhookInput, who: str,
           resolve: Resolver = _resolve) -> dict[str, Any]:  # fmt: skip
    unknown = sorted(set(inp.events) - set(EVENTS))
    if unknown:
        raise ValueError(f"Unknown events: {unknown}")
    url = check_url(inp.url, resolve)
    if not url.startswith("https://"):
        raise ValueError("Webhook endpoints must use https://")
    secret = secrets.token_urlsafe(32)
    row = conn.execute(
        """
        INSERT INTO webhooks (name, url, secret, events, created_by)
        VALUES (%s, %s, %s, %s, %s) RETURNING webhook_id::text
        """,
        (inp.name, url, secret, inp.events, who),
    ).fetchone()
    conn.commit()
    # The secret is shown once, at creation, so the receiver can verify signatures.
    return {"webhook_id": row[0], "secret": secret}


def list_webhooks(conn: psycopg.Connection) -> list[dict[str, Any]]:
    cur = conn.execute(
        """
        SELECT webhook_id::text, name, url, events, enabled, created_by, created_at,
               last_status, last_error, last_sent_at
        FROM webhooks ORDER BY created_at
        """
    )
    cols = [d.name for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def delete(conn: psycopg.Connection, webhook_id: str) -> None:
    if not conn.execute("DELETE FROM webhooks WHERE webhook_id = %s", (webhook_id,)).rowcount:
        raise ValueError("No such webhook")
    conn.commit()


def deliveries(conn: psycopg.Connection, limit: int = 50) -> list[dict[str, Any]]:
    cur = conn.execute(
        """
        SELECT d.delivery_id, d.webhook_id::text, w.name, d.event, d.status_code, d.error,
               d.created_at
        FROM webhook_deliveries d JOIN webhooks w USING (webhook_id)
        ORDER BY d.created_at DESC LIMIT %s
        """,
        (limit,),
    )
    cols = [d.name for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def deliver(
    url: str, secret: str, event: str, payload: dict[str, Any],
    client: httpx.Client | None = None, resolve: Resolver = _resolve,
) -> tuple[int | None, str | None]:  # fmt: skip
    """POST one signed payload. Returns (status code, error); never raises."""
    body = json.dumps(payload, default=str, separators=(",", ":")).encode()
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT,
               "X-BTSB-Event": event, "X-BTSB-Signature": sign(secret, body)}  # fmt: skip
    http = client or httpx.Client(timeout=10)
    try:
        resp = safe_request("POST", url, http, resolve, max_bytes=100_000,
                            content=body, headers=headers)  # fmt: skip
        ok = 200 <= resp.status_code < 300
        return resp.status_code, None if ok else f"HTTP {resp.status_code}"
    except Exception as exc:  # recorded on the webhook and in the delivery log
        logger.warning("Webhook delivery to %s failed: %s", url, exc)
        return None, f"{type(exc).__name__}: {exc}"[:500]
    finally:
        if client is None:
            http.close()


def dispatch(
    conn: psycopg.Connection, event: str, data: dict[str, Any], workspace_id: str | None = None,
    only: str | None = None, client: httpx.Client | None = None, resolve: Resolver = _resolve,
) -> int:  # fmt: skip
    """Send `event` to every enabled webhook subscribed to it (or just `only`). Returns the
    number delivered successfully."""
    rows = conn.execute(
        """
        SELECT webhook_id::text, url, secret FROM webhooks
        WHERE enabled AND (%(only)s::uuid IS NOT NULL AND webhook_id = %(only)s::uuid
                           OR %(only)s::uuid IS NULL AND %(event)s = ANY(events))
        """,
        {"only": only, "event": event},
    ).fetchall()
    payload = envelope(event, workspace_id, data)
    sent = 0
    for wid, url, secret in rows:
        status, error = deliver(url, secret, event, payload, client, resolve)
        conn.execute(
            "INSERT INTO webhook_deliveries (webhook_id, event, payload, status_code, error) "
            "VALUES (%s, %s, %s, %s, %s)",
            (wid, event, Jsonb(payload), status, error),
        )
        conn.execute(
            "UPDATE webhooks SET last_status = %s, last_error = %s, last_sent_at = now() "
            "WHERE webhook_id = %s",
            (status, error, wid),
        )
        sent += int(error is None)
    conn.commit()
    return sent
