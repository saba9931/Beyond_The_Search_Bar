"""The visibility model, retrained on the workspace's own stored answers after every round.

Same method as the offline research pipeline (src/modelling/train.py): question-grouped
cross-validation, a simple baseline every model must beat, odds ratios with errors clustered by
question. The difference is the data: every answer the AI engines have given this workspace,
read from the database, so the model learns from real rounds as soon as they are stored.

With too little data the model is not trained (an over-fitted model would invent drivers);
the report then shows descriptive rates with intervals and says how much more data is needed.
"""

from __future__ import annotations

import hashlib
import logging

import numpy as np
import pandas as pd
from sklearn.base import clone

from src.insights.models import AnswerRow, FactorEffect, Insight, LiveModel, NearMiss
from src.modelling.dataset import design_matrix
from src.modelling.train import (
    BASELINE,
    M1,
    InsufficientDataError,
    baseline_predict,
    choose_model,
    cross_validate,
    factor_rates,
    make_estimators,
    odds_ratios,
    summarise,
    tune_m1_c,
)

log = logging.getLogger(__name__)

FACTORS = ["engine", "question_type", "category", "language"]
MIN_QUESTIONS = 8  # distinct questions needed before cross-validation means anything
MIN_CLASS = 10  # answers needed on each side (named / not named)
MAX_SPLITS = 5
MIN_DRIVER_N = 5
NEAR_MISS_EXPECTED = 0.4
NEAR_MISS_SHORTFALL = 0.25
SEED = 42


def build_table(answers: list[AnswerRow], target: str) -> pd.DataFrame:
    """One row per usable answer: factors, question group and y = target named."""
    rows = [
        {
            "response_id": a.response_id,
            "run_id": a.run_id,
            "prompt_id": a.prompt_id,
            "prompt_text": a.prompt_text,
            "group_id": a.prompt_id,
            "engine": a.provider,
            "question_type": a.intent or "unknown",
            "category": a.category or "unknown",
            "language": a.language or "en",
            "y": int(bool(a.named.get(target))),
        }
        for a in answers
        if a.ok
    ]
    cols = ["response_id", "run_id", "prompt_id", "prompt_text", "group_id", *FACTORS, "y"]
    return pd.DataFrame(rows, columns=cols)


def fingerprint(table: pd.DataFrame) -> str:
    ids = ",".join(sorted(table["response_id"]))
    return hashlib.sha256(ids.encode()).hexdigest()[:16]


def _gate(table: pd.DataFrame, min_answers: int) -> str | None:
    """Why the model cannot be trained yet, or None when it can."""
    n, pos = len(table), int(table["y"].sum()) if len(table) else 0
    groups = table["group_id"].nunique() if n else 0
    needs = []
    if n < min_answers:
        needs.append(f"{min_answers - n} more answers")
    if groups < MIN_QUESTIONS:
        needs.append(f"{MIN_QUESTIONS - groups} more distinct questions")
    if pos < MIN_CLASS:
        needs.append(f"{MIN_CLASS - pos} more answers naming the brand")
    if n - pos < MIN_CLASS:
        needs.append(f"{MIN_CLASS - (n - pos)} more answers not naming it")
    return ", ".join(needs) or None


def drivers(table: pd.DataFrame) -> list[FactorEffect]:
    """Rate per factor level with Wilson 95% intervals, levels with enough answers only."""
    factors = [f for f in FACTORS if table[f].nunique() > 1]
    out = [
        FactorEffect(
            factor=r.factor,
            level=r.level,
            n=r.n,
            named=r.positives,
            rate=r.rate,
            ci_low=r.ci_low,
            ci_high=r.ci_high,
        )  # fmt: skip
        for r in factor_rates(table, factors)
        if r.n >= MIN_DRIVER_N
    ]
    overall = float(table["y"].mean()) if len(table) else 0.0
    return sorted(out, key=lambda d: abs(d.rate - overall), reverse=True)


def _predict_run(
    table: pd.DataFrame, X: pd.DataFrame | None, chosen: str | None, run_mask: np.ndarray
) -> np.ndarray | None:
    """Probability of being named for this round's answers, from the chosen model; the
    baseline (rates from other rounds) when no model was chosen."""
    if chosen and chosen != BASELINE and X is not None:
        est = make_estimators(SEED)[chosen]
        model = clone(est)
        y = table["y"].to_numpy()
        if chosen == M1:
            model.set_params(C=tune_m1_c(X, y, table["group_id"].to_numpy()))
        model.fit(X, y)
        return model.predict_proba(X[run_mask])[:, 1]
    other = table[~run_mask]
    if other.empty:
        return None
    return baseline_predict(other, table[run_mask])


def near_misses(table: pd.DataFrame, run_mask: np.ndarray, expected: np.ndarray) -> list[NearMiss]:
    run = table[run_mask].assign(expected=expected)
    out = []
    for pid, g in run.groupby("prompt_id"):
        exp, obs = float(g["expected"].mean()), float(g["y"].mean())
        if exp >= NEAR_MISS_EXPECTED and exp - obs >= NEAR_MISS_SHORTFALL:
            out.append(
                NearMiss(
                    prompt_id=str(pid),
                    prompt_text=str(g["prompt_text"].iloc[0]),
                    category=str(g["category"].iloc[0]),
                    expected=exp,
                    observed=obs,
                    n=len(g),
                )  # fmt: skip
            )
    return sorted(out, key=lambda m: m.expected - m.observed, reverse=True)


def fit_live_model(
    answers: list[AnswerRow],
    target: str,
    run_id: str,
    min_answers: int = 60,
    cv_repeats: int = 3,
) -> tuple[LiveModel, list[NearMiss]]:
    table = build_table(answers, target)
    n, pos = len(table), int(table["y"].sum()) if len(table) else 0
    base = {"n_answers": n, "n_named": pos,
            "n_questions": int(table["group_id"].nunique()) if n else 0}  # fmt: skip
    if not n:
        return LiveModel(status="no_data", reason="No answers stored yet.", **base), []

    fp = fingerprint(table)
    run_mask = (table["run_id"] == run_id).to_numpy()
    effects = drivers(table)
    blocked = _gate(table, min_answers)
    if blocked:
        expected = _predict_run(table, None, None, run_mask) if run_mask.any() else None
        misses = near_misses(table, run_mask, expected) if expected is not None else []
        return (
            LiveModel(
                status="descriptive",
                reason=f"Not trained yet: needs {blocked}.",
                drivers=effects,
                data_fingerprint=fp,
                **base,
            ),  # fmt: skip
            misses,
        )

    factors = [f for f in FACTORS if table[f].nunique() > 1]
    X, _refs, _dropped, _groups = design_matrix(table, factors)
    n_splits = min(MAX_SPLITS, int(table["group_id"].nunique()))
    try:
        folds, runs = cross_validate(table, X, n_splits, SEED, cv_repeats)
    except (InsufficientDataError, ValueError) as exc:
        log.warning("Live model not cross-validated: %s", exc)
        return (
            LiveModel(
                status="descriptive",
                reason=f"Not trained: {exc}",
                drivers=effects,
                data_fingerprint=fp,
                **base,
            ),  # fmt: skip
            [],
        )
    summary = summarise(folds, runs)
    chosen, why = choose_model(summary)
    warn: list[str] = []
    ors = odds_ratios(table, X, warn)
    expected = _predict_run(table, X, chosen, run_mask) if run_mask.any() else None
    misses = near_misses(table, run_mask, expected) if expected is not None else []
    return (
        LiveModel(
            status="trained",
            reason=why,
            chosen=chosen,
            scores=[
                {
                    "model": s.model,
                    "pr_auc_mean": s.pr_auc_mean,
                    "pr_auc_sd": s.pr_auc_sd,
                    "wins_vs_baseline": s.wins_vs_baseline,
                }
                for s in summary
            ],  # fmt: skip
            drivers=effects,
            odds_ratios=[o.model_dump() for o in ors],
            data_fingerprint=fp,
            **base,
        ),
        misses,
    )


def model_insights(model: LiveModel, misses: list[NearMiss], target: str) -> list[Insight]:
    """Plain-language findings from the model: strongest drivers and the closest wins."""
    out: list[Insight] = []
    overall = model.n_named / model.n_answers if model.n_answers else 0.0
    up = [d for d in model.drivers if d.ci_low is not None and d.ci_low > overall][:2]
    down = [d for d in model.drivers if d.ci_high is not None and d.ci_high < overall][:2]
    label = {"engine": "on", "question_type": "for", "category": "in", "language": "in"}
    for d, better in [*((d, True) for d in up), *((d, False) for d in down)]:
        where = f"{label.get(d.factor, 'for')} {d.level.replace('_', ' ')}"
        out.append(
            Insight(
                kind="driver",
                severity="low" if better else "medium",
                title=f"{target} is named {'more' if better else 'less'} often {where}",
                detail=(
                    f"{round(d.rate * 100)}% of {d.n} answers {where} name {target}, against "
                    f"{round(overall * 100)}% overall (95% interval "
                    f"{round((d.ci_low or 0) * 100)}–{round((d.ci_high or 0) * 100)}%). "
                    "Learned from every stored answer; an association, not proof of cause."
                ),
                brand=target,
                value=d.rate - overall,
                data=d.model_dump(),
            )
        )
    if misses:
        top = misses[:3]
        out.append(
            Insight(
                kind="near_miss",
                severity="medium",
                title=f"{len(misses)} question{'s' if len(misses) != 1 else ''} where "
                f"{target} is usually named but was missed",
                detail="Closest wins: "
                + "; ".join(
                    f"“{m.prompt_text}” (expected {round(m.expected * 100)}%, "
                    f"got {round(m.observed * 100)}%)"
                    for m in top
                ),  # fmt: skip
                brand=target,
                value=float(len(misses)),
                data={"prompts": [m.model_dump() for m in misses[:10]]},
            )
        )
    return out
