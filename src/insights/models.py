"""Input/output models for the live insights engine."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ENGINE_VERSION = "insights_v1"

Severity = Literal["high", "medium", "low", "info"]
InsightKind = Literal[
    "visibility_change",
    "competitor_lead",
    "source_gap",
    "near_miss",
    "sentiment",
    "driver",
    "data_quality",
]


# ---------------------------------------------------------------- inputs read from the database


class AnswerRow(BaseModel):
    """One stored answer and whether each brand is named in it (parser v1)."""

    response_id: str
    run_id: str
    provider: str
    prompt_id: str
    prompt_text: str
    category: str
    intent: str
    language: str
    started_at: str
    ok: bool
    named: dict[str, bool] = Field(default_factory=dict)  # brand -> named
    sentiment: dict[str, str | None] = Field(default_factory=dict)  # brand -> label


class CitationRow(BaseModel):
    response_id: str
    url: str
    domain: str
    domain_type: str | None = None
    owner_brand: str | None = None


class BrandRate(BaseModel):
    brand: str
    n: int
    named: int


class RunSnapshot(BaseModel):
    """Everything the engine needs about one round."""

    run_id: str
    provider: str
    started_at: str
    target: str
    brands: list[str]
    answers: list[AnswerRow]
    citations: list[CitationRow] = Field(default_factory=list)
    previous: list[BrandRate] = Field(default_factory=list)  # last comparable round
    previous_run_id: str | None = None


# ---------------------------------------------------------------- outputs


class Insight(BaseModel):
    kind: InsightKind
    severity: Severity
    title: str
    detail: str
    brand: str | None = None
    category: str | None = None
    value: float | None = None  # headline number (a rate, a change, a share)
    evidence_response_ids: list[str] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)


class SentimentMix(BaseModel):
    brand: str
    named: int
    labelled: int
    positive: int = 0
    neutral: int = 0
    negative: int = 0
    mixed: int = 0


class FactorEffect(BaseModel):
    factor: str
    level: str
    n: int
    named: int
    rate: float
    ci_low: float | None
    ci_high: float | None


class NearMiss(BaseModel):
    """A question where the target is usually expected but was not named this round."""

    prompt_id: str
    prompt_text: str
    category: str
    expected: float  # model (or baseline) probability of being named
    observed: float  # share of this round's answers naming the target
    n: int


class LiveModel(BaseModel):
    status: Literal["trained", "descriptive", "no_data"]
    reason: str
    n_answers: int
    n_named: int
    n_questions: int
    chosen: str | None = None
    scores: list[dict[str, Any]] = Field(default_factory=list)  # model, pr_auc_mean, sd, wins
    drivers: list[FactorEffect] = Field(default_factory=list)
    odds_ratios: list[dict[str, Any]] = Field(default_factory=list)
    data_fingerprint: str | None = None  # hash of the response ids learned from


class InsightInput(BaseModel):
    run_id: str
    min_answers_for_model: int = Field(default=60, ge=10)
    cv_repeats: int = Field(default=3, ge=1, le=20)


class InsightOutput(BaseModel):
    report_id: str | None = None
    run_id: str
    engine_version: str = ENGINE_VERSION
    n_answers: int
    n_answers_all: int
    headline: dict[str, Any] = Field(default_factory=dict)  # target, leader, rates per brand
    insights: list[Insight]
    model: LiveModel
    near_misses: list[NearMiss] = Field(default_factory=list)
    sentiment: list[SentimentMix] = Field(default_factory=list)
