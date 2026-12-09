"""Did a fix work? Compare before and after the day it went live, two ways.

1. AI answers (difference-in-differences). Questions in the fix's category are the treated
   group; every other question is the control. The effect is the change in how often the
   target is named on treated questions minus the change on control questions, so a general
   drift in an engine (a model update, a quiet week) is not credited to the fix.
2. Visits from AI assistants (rate ratio). Average daily AI-referred sessions in the window
   after go-live against the same-length window before, with a 95% interval (Poisson).

Both report "not enough data" instead of a number when the sample is too small.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit

import psycopg
from pydantic import BaseModel, Field

from src.business.traffic import TrafficRow
from src.insights.models import AnswerRow

MIN_CELL = 10  # answers needed in each of the four before/after x treated/control cells
WINDOW_DAYS = 28
MIN_DAYS_AFTER = 7
Z = 1.96


class ChangeInput(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    url: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, max_length=60)
    opportunity_id: str | None = None
    live_on: date


class Cell(BaseModel):
    n: int
    named: int

    @property
    def rate(self) -> float | None:
        return self.named / self.n if self.n else None


class DiDResult(BaseModel):
    status: str  # "measured" | "not_enough_data" | "no_category"
    reason: str
    treated_before: Cell | None = None
    treated_after: Cell | None = None
    control_before: Cell | None = None
    control_after: Cell | None = None
    effect: float | None = None  # difference-in-differences, in rate points (0.1 = 10 points)
    ci_low: float | None = None
    ci_high: float | None = None
    significant: bool | None = None


class TrafficImpact(BaseModel):
    status: str  # "measured" | "not_enough_data"
    reason: str
    days_before: int = 0
    days_after: int = 0
    sessions_before: int = 0
    sessions_after: int = 0
    per_day_before: float | None = None
    per_day_after: float | None = None
    ratio: float | None = None  # after / before
    ci_low: float | None = None
    ci_high: float | None = None
    page_filter: str | None = None


def _day(iso: str) -> date:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).date()


def did(answers: list[AnswerRow], target: str, category: str | None, live_on: date) -> DiDResult:
    if not category:
        return DiDResult(
            status="no_category",
            reason="Set the category the change targets to compare AI answers.",
        )
    cells = {k: Cell(n=0, named=0) for k in ("tb", "ta", "cb", "ca")}
    for a in answers:
        if not a.ok:
            continue
        key = ("t" if a.category == category else "c") + ("a" if _day(a.started_at) >= live_on
                                                            else "b")  # fmt: skip
        cells[key].n += 1
        cells[key].named += int(bool(a.named.get(target)))
    tb, ta, cb, ca = cells["tb"], cells["ta"], cells["cb"], cells["ca"]
    base = {"treated_before": tb, "treated_after": ta, "control_before": cb, "control_after": ca}
    small = [name for name, c in base.items() if c.n < MIN_CELL]
    if small:
        return DiDResult(
            status="not_enough_data",
            reason=f"Needs at least {MIN_CELL} answers in each group; too few in: "
            + ", ".join(s.replace("_", " ") for s in small)
            + ". Keep the weekly pulse running after the change goes live.",
            **base,
        )
    rates = [c.named / c.n for c in (tb, ta, cb, ca)]
    effect = (rates[1] - rates[0]) - (rates[3] - rates[2])
    se = math.sqrt(sum(p * (1 - p) / c.n for p, c in zip(rates, (tb, ta, cb, ca), strict=True)))
    lo, hi = effect - Z * se, effect + Z * se
    sig = lo > 0 or hi < 0
    return DiDResult(
        status="measured",
        reason=(
            f"Named {'more' if effect > 0 else 'less'} often on {category.replace('_', ' ')} "
            f"questions than on other questions after the change, by {effect * 100:+.1f} points "
            + ("(beyond noise)." if sig else "(within noise: not yet a proven effect).")
        ),
        effect=effect,
        ci_low=lo,
        ci_high=hi,
        significant=sig,
        **base,
    )


def traffic_impact(rows: list[TrafficRow], live_on: date, url: str | None,
                   today: date | None = None) -> TrafficImpact:  # fmt: skip
    """AI-referred sessions per day, after vs before go-live, optionally for one landing page."""
    path = urlsplit(url).path.rstrip("/") if url else None
    ai = [
        r
        for r in rows
        if r.ai_engine
        and (
            not path
            or r.landing_page.rstrip("/") == path
            or r.landing_page.rstrip("/").endswith(path)
        )
    ]
    if not rows:
        return TrafficImpact(
            status="not_enough_data", reason="Import your analytics (CSV) to measure visits."
        )
    last = min(today or date.max, max(r.day for r in rows))
    days_after = min(WINDOW_DAYS, (last - live_on).days + 1)
    if days_after < MIN_DAYS_AFTER:
        return TrafficImpact(
            status="not_enough_data",
            reason=f"Needs {MIN_DAYS_AFTER} days of data after go-live; have {max(days_after, 0)}.",
            page_filter=path,
        )
    first = min(r.day for r in rows)
    days_before = min(days_after, (live_on - first).days)
    if days_before < MIN_DAYS_AFTER:
        return TrafficImpact(status="not_enough_data",
                             reason="Needs at least a week of data before go-live.",
                             page_filter=path)  # fmt: skip
    b0 = live_on - timedelta(days=days_before)
    a1 = live_on + timedelta(days=days_after)
    before = sum(r.sessions for r in ai if b0 <= r.day < live_on)
    after = sum(r.sessions for r in ai if live_on <= r.day < a1)
    out = TrafficImpact(status="measured", reason="", days_before=days_before,
                        days_after=days_after, sessions_before=before, sessions_after=after,
                        per_day_before=before / days_before, per_day_after=after / days_after,
                        page_filter=path)  # fmt: skip
    if before == 0 or after == 0:
        out.status = "not_enough_data"
        out.reason = "No AI-referred visits in one of the windows, so no ratio can be formed."
        return out
    ratio = (after / days_after) / (before / days_before)
    se = math.sqrt(1 / after + 1 / before)
    out.ratio, out.ci_low, out.ci_high = ratio, ratio * math.exp(-Z * se), ratio * math.exp(Z * se)
    sig = out.ci_low > 1 or out.ci_high < 1
    out.reason = (
        f"AI-referred visits per day {'rose' if ratio > 1 else 'fell'} {abs(ratio - 1) * 100:.0f}% "
        f"in the {days_after} days after go-live "
        + ("(beyond day-to-day noise)." if sig else "(within day-to-day noise).")
    )
    return out


# ---------------------------------------------------------------- change log


def add_change(conn: psycopg.Connection, inp: ChangeInput, who: str) -> str:
    row = conn.execute(
        """
        INSERT INTO change_log (title, url, category, opportunity_id, live_on, created_by)
        VALUES (%s, %s, %s, %s, %s, %s) RETURNING change_id::text
        """,
        (inp.title, inp.url, inp.category, inp.opportunity_id, inp.live_on, who),
    ).fetchone()
    conn.commit()
    return row[0]


def list_changes(conn: psycopg.Connection) -> list[dict]:
    cur = conn.execute(
        """
        SELECT change_id::text, title, url, category, opportunity_id::text, live_on,
               created_by, created_at
        FROM change_log ORDER BY live_on DESC, created_at DESC
        """
    )
    cols = [d.name for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def delete_change(conn: psycopg.Connection, change_id: str) -> None:
    if not conn.execute("DELETE FROM change_log WHERE change_id = %s", (change_id,)).rowcount:
        raise ValueError("No such change")
    conn.commit()


def get_change(conn: psycopg.Connection, change_id: str) -> dict:
    rows = [c for c in list_changes(conn) if c["change_id"] == change_id]
    if not rows:
        raise LookupError("No such change")
    return rows[0]
