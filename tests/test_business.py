"""Business numbers: analytics import, the "did it work" tests, and the pulse schedule."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from src.automation.schedule import DueSchedule, next_run
from src.automation.scheduler import Scheduler
from src.business.impact import did, traffic_impact
from src.business.traffic import TrafficRow, ai_engine, parse_csv, summarise
from src.insights.models import AnswerRow

T = "Sephora India"

GA4 = """# ----------------------------------------
# Traffic acquisition
# 20261101-20261130
# ----------------------------------------
Date,Session source / medium,Landing page,Sessions,Key events,Total revenue
20261102,chatgpt.com / referral,/sunscreen,12,1,"1,250.50"
20261102,google / organic,/,300,9,9000
20261102,chatgpt.com / referral,/sunscreen,3,0,0
20261109,perplexity / referral,/faq,5,,
"""


# ---------------------------------------------------------------- traffic import


def test_ai_engine_matches_referrers():
    assert ai_engine("chatgpt.com / referral") == "chatgpt"
    assert ai_engine("gemini.google.com") == "gemini"
    assert ai_engine("google / organic") is None


def test_parse_ga4_export_merges_duplicates_and_reads_numbers():
    rows = parse_csv(GA4)
    assert len(rows) == 3
    gpt = next(r for r in rows if r.ai_engine == "chatgpt")
    assert gpt.day == date(2026, 11, 2) and gpt.sessions == 15
    assert gpt.conversions == 1 and gpt.revenue == 1250.5
    ppx = next(r for r in rows if r.ai_engine == "perplexity")
    assert ppx.conversions is None


def test_parse_accepts_other_header_names_and_date_formats():
    rows = parse_csv("day,source,visits\n2026-11-02,claude.ai,4\n03/11/2026,bing,2\n")
    assert [r.day for r in rows] == [date(2026, 11, 2), date(2026, 11, 3)]


@pytest.mark.parametrize("text,msg", [
    ("", "no header"),
    ("date,sessions\n20261101,3\n", "Missing column"),
    ("date,source,sessions\n", "no data rows"),
    ("date,source,sessions\nyesterday,x,3\n", "Line 2"),
])  # fmt: skip
def test_parse_rejects_bad_files(text, msg):
    with pytest.raises(ValueError, match=msg):
        parse_csv(text)


def test_summary_splits_ai_traffic_by_week_engine_and_page():
    s = summarise(parse_csv(GA4))
    assert s.has_data and s.sessions == 320 and s.ai_sessions == 20
    assert [w.week for w in s.weeks] == [date(2026, 11, 2), date(2026, 11, 9)]
    assert s.by_engine[0]["engine"] == "chatgpt" and s.top_pages[0]["page"] == "/sunscreen"
    assert summarise([]).has_data is False


# ---------------------------------------------------------------- did it work: AI answers


def answer(i: int, cat: str, day: date, named: bool) -> AnswerRow:
    return AnswerRow(response_id=f"r{i}", run_id="r", provider="gemini", prompt_id="p",
                     prompt_text="q", category=cat, intent="recommendation", language="en",
                     started_at=f"{day.isoformat()}T09:00:00Z", ok=True,
                     named={T: named})  # fmt: skip


def panel(before_t: float, after_t: float, before_c: float, after_c: float, n: int = 40):
    live = date(2026, 11, 15)
    out, k = [], 0
    for cat, day, rate in [("sunscreen", live - timedelta(days=7), before_t),
                           ("sunscreen", live + timedelta(days=7), after_t),
                           ("makeup", live - timedelta(days=7), before_c),
                           ("makeup", live + timedelta(days=7), after_c)]:  # fmt: skip
        for j in range(n):
            out.append(answer(k, cat, day, j < rate * n))
            k += 1
    return out, live


def test_did_measures_a_real_lift():
    rows, live = panel(0.2, 0.7, 0.3, 0.3)
    r = did(rows, T, "sunscreen", live)
    assert r.status == "measured" and r.significant and round(r.effect, 2) == 0.5


def test_did_nets_out_a_change_that_hit_every_category():
    rows, live = panel(0.2, 0.5, 0.2, 0.5)
    r = did(rows, T, "sunscreen", live)
    assert r.status == "measured" and abs(r.effect) < 1e-9 and not r.significant


def test_did_needs_a_category_and_enough_answers():
    rows, live = panel(0.2, 0.7, 0.3, 0.3, n=4)
    assert did(rows, T, None, live).status == "no_category"
    r = did(rows, T, "sunscreen", live)
    assert r.status == "not_enough_data" and "treated before" in r.reason


# ---------------------------------------------------------------- did it work: visits


def visits(live: date, before: int, after: int, days: int = 21) -> list[TrafficRow]:
    out = []
    for d in range(-days, days):
        day = live + timedelta(days=d)
        out.append(TrafficRow(day=day, source="chatgpt.com", landing_page="/sunscreen",
                              sessions=after if d >= 0 else before,
                              ai_engine="chatgpt"))  # fmt: skip
        out.append(TrafficRow(day=day, source="google", sessions=100))
    return out


def test_traffic_impact_measures_rate_ratio():
    live = date(2026, 11, 15)
    r = traffic_impact(visits(live, 10, 20), live, "https://sephora.in/sunscreen")
    assert r.status == "measured" and round(r.ratio, 2) == 2.0 and r.ci_low > 1
    assert r.page_filter == "/sunscreen"


def test_traffic_impact_waits_for_enough_days():
    live = date(2026, 11, 15)
    assert traffic_impact([], live, None).status == "not_enough_data"
    r = traffic_impact(visits(live, 10, 20, days=3), live, None)
    assert r.status == "not_enough_data" and "days of data after" in r.reason


def test_traffic_impact_without_visits_in_a_window():
    live = date(2026, 11, 15)
    r = traffic_impact(visits(live, 0, 20), live, None)
    assert r.status == "not_enough_data" and r.sessions_before == 0


# ---------------------------------------------------------------- pulse schedule


def test_next_run_weekly_and_daily():
    wed = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)  # a Wednesday
    assert next_run("weekly", 0, 3, wed) == datetime(2026, 12, 14, 3, tzinfo=UTC)
    assert next_run("weekly", 2, 11, wed) == datetime(2026, 12, 9, 11, tzinfo=UTC)
    assert next_run("weekly", 2, 10, wed) == datetime(2026, 12, 16, 10, tzinfo=UTC)
    assert next_run("daily", 0, 3, wed) == datetime(2026, 12, 10, 3, tzinfo=UTC)


def test_scheduler_tick_starts_each_due_pulse_and_survives_failures(monkeypatch):
    import src.automation.scheduler as sch

    due = [DueSchedule(schedule_id=s, workspace_id="ws", panel_version="v0", providers=None,
                       repeats=1) for s in ("a", "b")]  # fmt: skip

    class Conn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(sch, "get_conn", lambda: Conn())
    monkeypatch.setattr(sch, "claim_due", lambda conn: due)
    started = []

    def start(d):
        if d.schedule_id == "a":
            raise RuntimeError("queue full")
        started.append(d.schedule_id)

    assert Scheduler(start).tick() == 2 and started == ["b"]


def test_scheduler_thread_starts_and_stops():
    s = Scheduler(lambda d: None, tick_seconds=3600)
    s.start()
    assert s._thread and s._thread.is_alive()
    s.stop()
    assert not s._thread.is_alive()
