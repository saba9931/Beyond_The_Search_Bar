"""Live insights engine: rule findings, the live model and the report (no database, no API)."""

from __future__ import annotations

import random

from src.insights import InsightInput, analyse
from src.insights import analysis as A
from src.insights.live_model import build_table, fit_live_model, near_misses
from src.insights.models import AnswerRow, BrandRate, CitationRow, InsightOutput, RunSnapshot

T, N, R = "Sephora India", "Nykaa", "Tira"
BRANDS = [T, N, R]


def ans(i: int, cat: str = "skincare", named: tuple[str, ...] = (), ok: bool = True,
        run: str = "run-1", provider: str = "gemini", prompt: str | None = None,
        sentiment: dict | None = None, day: str = "2026-11-20") -> AnswerRow:  # fmt: skip
    return AnswerRow(
        response_id=f"r{i}", run_id=run, provider=provider, prompt_id=prompt or f"p{i % 10}",
        prompt_text=f"question {prompt or i % 10}", category=cat, intent="recommendation",
        language="en", started_at=f"{day}T10:00:00+00:00", ok=ok,
        named={b: b in named for b in BRANDS}, sentiment=sentiment or {},
    )  # fmt: skip


def snap(answers, **kw) -> RunSnapshot:
    return RunSnapshot(run_id="run-1", provider="gemini", started_at="2026-11-20", target=T,
                       brands=BRANDS, answers=answers, **kw)  # fmt: skip


# ---------------------------------------------------------------- rules


def test_brand_rates_ignore_failed_answers():
    rates = A.brand_rates([ans(1, named=(T,)), ans(2, ok=False, named=(T,)), ans(3)], BRANDS)
    assert rates[T].n == 2 and rates[T].named == 1


def test_headline_names_leader():
    h = A.headline(snap([ans(1, named=(N,)), ans(2, named=(N, T)), ans(3, named=(N,))]))
    assert h["leader"] == N and h["leader_rate"] == 1.0 and round(h["target_rate"], 2) == 0.33


def test_headline_empty_round_has_no_leader():
    h = A.headline(snap([]))
    assert h["leader"] is None and h["target_rate"] is None and h["n"] == 0


def test_visibility_change_flags_a_real_drop_for_the_target():
    now = [ans(i, named=(T,) if i < 5 else ()) for i in range(50)]  # 10%
    out = A.visibility_changes(snap(now, previous=[BrandRate(brand=T, n=50, named=30)]))
    assert out[0].severity == "high" and out[0].data["p_value"] < 0.05


def test_visibility_noise_reports_steady_target_and_hides_rivals():
    now = [ans(i, named=(T, N) if i < 5 else ()) for i in range(10)]
    prev = [BrandRate(brand=T, n=10, named=6), BrandRate(brand=N, n=10, named=6)]
    out = A.visibility_changes(snap(now, previous=prev))
    assert [i.brand for i in out] == [T] and out[0].severity == "info"


def test_no_previous_round_means_no_change_finding():
    assert A.visibility_changes(snap([ans(1, named=(T,))])) == []


def test_competitor_lead_needs_enough_answers_and_a_gap():
    rows = [ans(i, cat="makeup", named=(N,)) for i in range(6)]
    out = A.competitor_leads(snap(rows))
    assert (
        out[0].brand == N and out[0].severity == "high" and len(out[0].evidence_response_ids) == 6
    )
    assert A.competitor_leads(snap(rows[:3])) == []  # below MIN_CATEGORY_ANSWERS


def test_source_gap_counts_sites_cited_when_target_missing():
    rows = [ans(1, named=(N,)), ans(2, named=(N,)), ans(3, named=(T,))]
    cites = [CitationRow(response_id="r1", url="u", domain="reddit.com"),
             CitationRow(response_id="r2", url="u", domain="reddit.com"),
             CitationRow(response_id="r3", url="u", domain="sephora.in",
                         owner_brand=T)]  # fmt: skip
    out = A.source_gaps(snap(rows, citations=cites))
    assert "reddit.com" in out[0].title and out[0].data["n_answers"] == 2


def test_source_gap_without_citations_is_silent():
    assert A.source_gaps(snap([ans(1, named=(N,))])) == []


def test_sentiment_findings_need_enough_labels():
    few = [ans(i, named=(T,), sentiment={T: "negative"}) for i in range(3)]
    s = snap(few)
    assert A.sentiment_findings(s, A.sentiment_mix(s)) == []
    many = [ans(i, named=(T, N), sentiment={T: "negative" if i < 3 else "neutral",
                                            N: "positive"}) for i in range(8)]  # fmt: skip
    s = snap(many)
    out = A.sentiment_findings(s, A.sentiment_mix(s))
    assert {i.severity for i in out} == {"high", "medium"}


def test_data_quality_flags_errors_and_small_rounds():
    rows = [ans(i, ok=i > 3) for i in range(10)]
    kinds = [i.title for i in A.data_quality(snap(rows))]
    assert any("got no answer" in t for t in kinds) and any("Small round" in t for t in kinds)
    assert A.data_quality(snap([ans(i) for i in range(30)])) == []


# ---------------------------------------------------------------- live model


def history(n_rounds: int = 4, per_round: int = 24) -> list[AnswerRow]:
    """Skincare questions usually name the target; makeup questions rarely do."""
    rng = random.Random(7)
    out, k = [], 0
    for r in range(n_rounds):
        for j in range(per_round):
            cat = "skincare" if j % 2 else "makeup"
            p = 0.8 if cat == "skincare" else 0.15
            named = (T,) if rng.random() < p else (N,)
            out.append(ans(k, cat=cat, named=named, run=f"run-{r}", prompt=f"{cat}-{j % 12}",
                           provider="gemini" if r % 2 else "perplexity"))  # fmt: skip
            k += 1
    return out


def test_model_with_no_answers_reports_no_data():
    model, misses = fit_live_model([], T, "run-1")
    assert model.status == "no_data" and misses == []


def test_model_stays_descriptive_until_the_data_gate_is_met():
    rows = history(1, 12)
    model, _ = fit_live_model(rows, T, "run-0")
    assert model.status == "descriptive" and "more answers" in model.reason
    assert model.data_fingerprint


def test_model_trains_on_live_history_and_finds_the_category_driver():
    rows = history()
    model, _ = fit_live_model(rows, T, "run-3", cv_repeats=1)
    assert model.status == "trained" and model.chosen and model.scores
    cat = {d.level: d.rate for d in model.drivers if d.factor == "category"}
    assert cat["skincare"] > cat["makeup"]


def test_near_misses_flag_questions_usually_won():
    rows = history(2, 12)
    table = build_table(rows, T)
    mask = (table["run_id"] == "run-1").to_numpy()
    expected = [0.9] * int(mask.sum())
    table.loc[mask, "y"] = 0
    misses = near_misses(table, mask, expected)
    assert misses and all(m.observed == 0 and m.expected == 0.9 for m in misses)


# ---------------------------------------------------------------- engine


class FakeRepo:
    def __init__(self, snapshot: RunSnapshot, every: list[AnswerRow]) -> None:
        self.snap, self.every, self.saved = snapshot, every, None

    def snapshot(self, run_id: str) -> RunSnapshot:
        return self.snap

    def all_answers(self) -> list[AnswerRow]:
        return self.every

    def save(self, out: InsightOutput) -> str:
        self.saved = out
        return "rep-1"


def test_analyse_ranks_and_saves_a_report():
    rows = [ans(i, cat="makeup", named=(N,)) for i in range(6)]
    repo = FakeRepo(snap(rows), rows)
    out = analyse(InsightInput(run_id="run-1"), repo)
    assert out.report_id == "rep-1" and repo.saved is out
    assert out.insights[0].severity == "high" and out.headline["leader"] == N
    sev = [i.severity for i in out.insights]
    order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    assert sev == sorted(sev, key=order.get)


def test_analyse_keeps_rule_findings_when_the_model_fails(monkeypatch):
    import src.insights.engine as engine

    def boom(*a, **k):
        raise RuntimeError("model exploded")

    monkeypatch.setattr(engine, "fit_live_model", boom)
    rows = [ans(i, cat="makeup", named=(N,)) for i in range(6)]
    out = analyse(InsightInput(run_id="run-1"), FakeRepo(snap(rows), rows), save=False)
    assert out.model.status == "no_data" and any(i.kind == "competitor_lead" for i in out.insights)
    assert out.report_id is None
