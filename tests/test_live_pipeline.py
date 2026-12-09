"""The automatic chain after every round, and the pulse. Database and engines are faked."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from src import services


class Conn:
    def __init__(self):
        self.sql = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.sql.append(sql)

        class Cur:
            def fetchall(self):
                return [("o1", "Gap", "not_mentioned", "sunscreen", 40.0)]

            def fetchone(self):
                return ("pulse-1",)

        return Cur()

    def commit(self):
        pass

    def rollback(self):
        pass


@pytest.fixture
def chain(monkeypatch):
    import src.diagnostics.classifier as classifier
    import src.insights as insights
    import src.insights.briefs as briefs
    import src.integrations.webhooks as webhooks

    calls: dict = {"events": [], "briefs": []}
    conn = Conn()
    monkeypatch.setattr(services, "get_conn", lambda: conn)
    monkeypatch.setattr(services, "diagnose_run", lambda rid: {"n_responses": 3})
    monkeypatch.setattr(classifier, "labeller", lambda s: ("gemini-x", "k", None))
    monkeypatch.setattr(services, "classify_mentions",
                        lambda *a, **k: SimpleNamespace(n_classified=2, n_failed=0))  # fmt: skip
    monkeypatch.setattr(services, "opportunities_for", lambda rid: [("o1", 40.0), ("o2", 5.0)])
    monkeypatch.setattr(briefs, "brief_for", lambda c, oid: calls["briefs"].append(oid))
    report = SimpleNamespace(report_id="rep-1", headline={"target_rate": 0.4}, insights=[],
                             model=SimpleNamespace(status="descriptive"))  # fmt: skip
    monkeypatch.setattr(insights, "analyse", lambda inp, repo: report)
    monkeypatch.setattr(webhooks, "dispatch",
                        lambda c, event, data, **k: calls["events"].append(event) or 1)  # fmt: skip
    return calls, monkeypatch


def test_every_step_runs_and_webhooks_fire(chain):
    calls, _ = chain
    stages = []
    out = services.analyse_run("run-1", on_stage=stages.append)
    assert stages == ["measuring", "sentiment", "gaps", "briefs", "insights"]
    assert out["labelled"] == 2 and out["n_gaps"] == 2 and out["n_briefs"] == 2
    assert out["report_id"] == "rep-1" and out["errors"] == {}
    assert calls["briefs"] == ["o1", "o2"]
    assert calls["events"] == ["insights.ready", "gap.found"]  # o1 is above the threshold


def test_a_failing_step_does_not_stop_the_rest(chain):
    calls, mp = chain

    def quota(*a, **k):
        raise RuntimeError("429 quota")

    mp.setattr(services, "classify_mentions", quota)
    out = services.analyse_run("run-1")
    assert "quota" in out["errors"]["sentiment"] and out["report_id"] == "rep-1"
    assert calls["events"][0] == "insights.ready"


def test_no_labelling_key_skips_sentiment(chain):
    _, mp = chain
    import src.diagnostics.classifier as classifier

    mp.setattr(classifier, "labeller", lambda s: None)
    stages = []
    services.analyse_run("run-1", on_stage=stages.append)
    assert "sentiment" not in stages


def test_measuring_failure_is_raised(chain):
    _, mp = chain

    def broken(rid):
        raise RuntimeError("run not found")

    mp.setattr(services, "diagnose_run", broken)
    with pytest.raises(RuntimeError, match="run not found"):
        services.analyse_run("run-x")


def test_pulse_asks_analyses_and_records(chain, monkeypatch):
    calls, _ = chain
    import src.automation.schedule as schedule

    monkeypatch.setattr(services, "keyed_providers", lambda s, names=None: ["gemini"])
    monkeypatch.setattr(services, "discover", lambda *a, **k: ["run-1", "run-2"])
    finished = []
    monkeypatch.setattr(schedule, "finish", lambda c, sid, st, err: finished.append((sid, st)))
    out = services.run_pulse("sched-1", "v0", None, 1)
    assert out["status"] == "completed" and out["rounds"] == 2 and out["pulse_id"] == "pulse-1"
    assert finished == [("sched-1", "completed")]
    assert calls["events"][-1] == "pulse.completed"


def test_pulse_without_keys_fails_and_is_recorded(chain, monkeypatch):
    import src.automation.schedule as schedule

    monkeypatch.setattr(services, "keyed_providers", lambda s, names=None: [])
    finished = []
    monkeypatch.setattr(schedule, "finish", lambda c, sid, st, err: finished.append((st, err)))
    with pytest.raises(RuntimeError, match="API key"):
        services.run_pulse("sched-1", "v0", None, 1)
    assert finished[0][0] == "failed" and "API key" in finished[0][1]
