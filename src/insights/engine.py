"""Live insights: run after every round, as soon as its answers are stored and parsed.

    analyse(InsightInput(run_id=...), repo) -> InsightOutput

Combines the rule findings for the round (src/insights/analysis.py) with the visibility model
retrained on every stored answer (src/insights/live_model.py), and saves one report per round.
"""

from __future__ import annotations

import logging

from src.insights import analysis
from src.insights.live_model import fit_live_model, model_insights
from src.insights.models import Insight, InsightInput, InsightOutput, LiveModel
from src.insights.repository import InsightRepository

logger = logging.getLogger(__name__)

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}


def rank(insights: list[Insight]) -> list[Insight]:
    """Most severe first; within a severity, the larger headline number first."""
    return sorted(insights, key=lambda i: (SEVERITY_ORDER[i.severity], -abs(i.value or 0.0)))


def analyse(inp: InsightInput, repo: InsightRepository, save: bool = True) -> InsightOutput:
    snap = repo.snapshot(inp.run_id)
    every = repo.all_answers()
    mix = analysis.sentiment_mix(snap)
    found: list[Insight] = [
        *analysis.data_quality(snap),
        *analysis.visibility_changes(snap),
        *analysis.competitor_leads(snap),
        *analysis.source_gaps(snap),
        *analysis.sentiment_findings(snap, mix),
    ]
    try:
        model, misses = fit_live_model(every, snap.target, inp.run_id,
                                       inp.min_answers_for_model, inp.cv_repeats)  # fmt: skip
    except Exception:
        # The rule findings stand on their own; a model failure must not lose them.
        logger.exception("Live model failed for run %s", inp.run_id)
        model = LiveModel(status="no_data", reason="The model step failed; see the API log.",
                          n_answers=len(every), n_named=0, n_questions=0)  # fmt: skip
        misses = []
    found += model_insights(model, misses, snap.target)
    out = InsightOutput(
        run_id=inp.run_id,
        n_answers=len(analysis.ok_answers(snap.answers)),
        n_answers_all=sum(1 for a in every if a.ok),
        headline=analysis.headline(snap),
        insights=rank(found),
        model=model,
        near_misses=misses,
        sentiment=mix,
    )
    if save:
        out.report_id = repo.save(out)
    return out
