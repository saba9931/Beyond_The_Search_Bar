"""Business numbers: visits, conversions and revenue that AI assistants send to the site.

Imported from the site's analytics as CSV (a GA4 "Traffic acquisition" or "Landing page"
export, or any file with the same columns), so no analytics account is connected yet.

    parse_csv(text) -> list[TrafficRow]
    import_csv(conn, text, filename, who) -> ImportResult
    summary(conn) -> TrafficSummary
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import defaultdict
from datetime import date, datetime, timedelta

import psycopg
from pydantic import BaseModel

# Referrer domains of AI assistants, matched against the session source.
AI_SOURCES: dict[str, tuple[str, ...]] = {
    "chatgpt": ("chatgpt.com", "chat.openai.com", "openai.com"),
    "perplexity": ("perplexity.ai", "perplexity"),
    "gemini": ("gemini.google.com", "bard.google.com"),
    "copilot": ("copilot.microsoft.com", "bing.com/chat", "edgeservices.bing.com"),
    "claude": ("claude.ai",),
    "meta_ai": ("meta.ai",),
    "deepseek": ("deepseek.com", "chat.deepseek.com"),
    "you": ("you.com",),
}

# Accepted header names (lower-case, spaces collapsed) for each field.
HEADERS = {
    "day": ("date", "day", "session date"),
    "source": (
        "session source",
        "source",
        "session source / medium",
        "source / medium",
        "first user source",
        "referrer",
        "session source/medium",
    ),  # fmt: skip
    "landing_page": (
        "landing page",
        "landing page + query string",
        "page path",
        "landing_page",
    ),  # fmt: skip
    "sessions": ("sessions", "visits", "users", "total users"),
    "conversions": ("conversions", "key events", "transactions", "purchases", "orders"),
    "revenue": ("revenue", "total revenue", "purchase revenue", "ecommerce revenue"),
}


class TrafficRow(BaseModel):
    day: date
    source: str
    landing_page: str = ""
    sessions: int
    conversions: float | None = None
    revenue: float | None = None
    ai_engine: str | None = None


class ImportResult(BaseModel):
    import_id: str
    n_rows: int
    n_ai_rows: int
    first_day: date | None
    last_day: date | None


class WeekPoint(BaseModel):
    week: date  # Monday of the week
    sessions: int
    ai_sessions: int
    ai_conversions: float
    ai_revenue: float


class TrafficSummary(BaseModel):
    has_data: bool
    first_day: date | None = None
    last_day: date | None = None
    sessions: int = 0
    ai_sessions: int = 0
    ai_conversions: float = 0.0
    ai_revenue: float = 0.0
    weeks: list[WeekPoint] = []
    by_engine: list[dict] = []
    top_pages: list[dict] = []


def ai_engine(source: str) -> str | None:
    s = source.lower()
    for engine, needles in AI_SOURCES.items():
        if any(n in s for n in needles):
            return engine
    return None


def _key(h: str) -> str:
    return re.sub(r"\s+", " ", h.strip().lower().lstrip("﻿"))


def _num(v: str | None) -> float | None:
    if v is None or not v.strip():
        return None
    cleaned = re.sub(r"[^\d.\-]", "", v.replace(",", ""))
    return float(cleaned) if cleaned not in {"", "-", "."} else None


def _day(v: str) -> date:
    v = v.strip()
    for fmt in ("%Y%m%d", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unrecognised date {v!r} (use YYYY-MM-DD or YYYYMMDD)")


def parse_csv(text: str) -> list[TrafficRow]:
    """Rows from a CSV export. GA4 exports start with '#' comment lines; they are skipped."""
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    reader = csv.DictReader(io.StringIO("\n".join(lines)))
    if not reader.fieldnames:
        raise ValueError("The file has no header row.")
    cols = {_key(h): h for h in reader.fieldnames}
    pick = {f: next((cols[a] for a in names if a in cols), None) for f, names in HEADERS.items()}
    missing = [f for f in ("day", "source", "sessions") if not pick[f]]
    if missing:
        raise ValueError(
            f"Missing column(s): {', '.join(missing)}. Found: {', '.join(reader.fieldnames)}"
        )
    merged: dict[tuple[date, str, str], TrafficRow] = {}
    for i, r in enumerate(reader, start=2):
        try:
            day = _day(r[pick["day"]] or "")
        except ValueError as exc:
            raise ValueError(f"Line {i}: {exc}") from exc
        source = (r[pick["source"]] or "(not set)").strip()[:300]
        page = (r[pick["landing_page"]] or "").strip()[:500] if pick["landing_page"] else ""
        sessions = int(_num(r[pick["sessions"]]) or 0)
        conv = _num(r[pick["conversions"]]) if pick["conversions"] else None
        rev = _num(r[pick["revenue"]]) if pick["revenue"] else None
        key = (day, source, page)
        if key in merged:  # same day/source/page twice in one file: add up
            m = merged[key]
            m.sessions += sessions
            if conv is not None:
                m.conversions = (m.conversions or 0) + conv
            if rev is not None:
                m.revenue = (m.revenue or 0) + rev
        else:
            merged[key] = TrafficRow(day=day, source=source, landing_page=page, sessions=sessions,
                                     conversions=conv, revenue=rev,
                                     ai_engine=ai_engine(source))  # fmt: skip
    if not merged:
        raise ValueError("The file has no data rows.")
    return list(merged.values())


def import_csv(conn: psycopg.Connection, text: str, filename: str | None, who: str) -> ImportResult:
    rows = parse_csv(text)
    sha = hashlib.sha256(text.encode()).hexdigest()
    with conn.transaction():
        imp = conn.execute(
            "INSERT INTO traffic_imports (filename, sha256, n_rows, imported_by) "
            "VALUES (%s, %s, %s, %s) RETURNING import_id::text",
            (filename, sha, len(rows), who),
        ).fetchone()[0]
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO traffic_daily
                  (day, source, landing_page, sessions, conversions, revenue, ai_engine, import_id)
                VALUES (%(day)s, %(source)s, %(landing_page)s, %(sessions)s, %(conversions)s,
                        %(revenue)s, %(ai_engine)s, %(import_id)s)
                ON CONFLICT (workspace_id, day, source, landing_page) DO UPDATE
                SET sessions = EXCLUDED.sessions, conversions = EXCLUDED.conversions,
                    revenue = EXCLUDED.revenue, ai_engine = EXCLUDED.ai_engine,
                    import_id = EXCLUDED.import_id
                """,
                [{**r.model_dump(), "import_id": imp} for r in rows],
            )
    days = [r.day for r in rows]
    return ImportResult(import_id=imp, n_rows=len(rows),
                        n_ai_rows=sum(1 for r in rows if r.ai_engine),
                        first_day=min(days), last_day=max(days))  # fmt: skip


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def summarise(rows: list[TrafficRow]) -> TrafficSummary:
    """Pure: the dashboard's view of the imported rows."""
    if not rows:
        return TrafficSummary(has_data=False)
    weeks: dict[date, WeekPoint] = {}
    engines: dict[str, dict] = defaultdict(lambda: {"sessions": 0, "conversions": 0.0,
                                                    "revenue": 0.0})  # fmt: skip
    pages: dict[str, int] = defaultdict(int)
    for r in rows:
        w = weeks.setdefault(monday(r.day), WeekPoint(week=monday(r.day), sessions=0,
                                                      ai_sessions=0, ai_conversions=0.0,
                                                      ai_revenue=0.0))  # fmt: skip
        w.sessions += r.sessions
        if r.ai_engine:
            w.ai_sessions += r.sessions
            w.ai_conversions += r.conversions or 0
            w.ai_revenue += r.revenue or 0
            e = engines[r.ai_engine]
            e["sessions"] += r.sessions
            e["conversions"] += r.conversions or 0
            e["revenue"] += r.revenue or 0
            if r.landing_page:
                pages[r.landing_page] += r.sessions
    pts = sorted(weeks.values(), key=lambda p: p.week)
    return TrafficSummary(
        has_data=True,
        first_day=min(r.day for r in rows),
        last_day=max(r.day for r in rows),
        sessions=sum(p.sessions for p in pts),
        ai_sessions=sum(p.ai_sessions for p in pts),
        ai_conversions=sum(p.ai_conversions for p in pts),
        ai_revenue=sum(p.ai_revenue for p in pts),
        weeks=pts,
        by_engine=sorted(
            ({"engine": k, **v} for k, v in engines.items()),
            key=lambda e: e["sessions"],
            reverse=True,
        ),  # fmt: skip
        top_pages=[
            {"page": p, "ai_sessions": n}
            for p, n in sorted(pages.items(), key=lambda t: t[1], reverse=True)[:10]
        ],
    )


def load_rows(conn: psycopg.Connection) -> list[TrafficRow]:
    cur = conn.execute(
        "SELECT day, source, landing_page, sessions, conversions::float, revenue::float, ai_engine "
        "FROM traffic_daily ORDER BY day"
    )
    return [TrafficRow(day=r[0], source=r[1], landing_page=r[2], sessions=r[3], conversions=r[4],
                       revenue=r[5], ai_engine=r[6]) for r in cur.fetchall()]  # fmt: skip


def summary(conn: psycopg.Connection) -> TrafficSummary:
    return summarise(load_rows(conn))
