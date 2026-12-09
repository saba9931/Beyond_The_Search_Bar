"""Wire each engine to Postgres. The agent, the experimentation lab, scripts and UI call
these instead of repeating connection and repository setup."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from src.config import Settings, get_settings
from src.copilot import DraftInput, draft_content
from src.copilot.repository import PostgresCopilotRepository, review_variant
from src.db import get_conn
from src.diagnostics import (
    AccuracyInput,
    ClassifyInput,
    DiagnoseInput,
    check_accuracy,
    classify_mentions,
    diagnose,
)
from src.diagnostics.repository import PostgresDiagnosticsRepository, sync_reference
from src.discovery import DiscoveryInput, run_discovery
from src.discovery.models import CUSTOM_PANEL, PromptRow
from src.discovery.panel import (
    load_db_prompts,
    load_panel,
    panel_path,
    sync_prompts,
)
from src.discovery.repository import PostgresRunRepository
from src.experimentation import CreateExperimentInput, RetestInput, create_experiment, run_retest
from src.experimentation.repository import PostgresExperimentRepository
from src.opportunities import OpportunityInput, find_opportunities
from src.opportunities.repository import PostgresOpportunityRepository
from src.tenancy import project_for

logger = logging.getLogger(__name__)


def discover(
    panel_version: str,
    providers: list[str] | None = None,
    repeats: int = 1,
    limit: int | None = None,
    prompt_ids: list[str] | None = None,
    run_type: str = "baseline",
    settings: Settings | None = None,
    on_progress: Callable[[str, int, int], None] | None = None,
    custom_prompts: list[PromptRow] | None = None,
) -> list[str]:
    """Run discovery. For the custom prompt set, pass `custom_prompts` (new questions) or
    `prompt_ids` of custom questions already stored (re-asks, e.g. experiment re-tests)."""
    settings = settings or get_settings()
    with get_conn() as conn:
        # Brands, market and language come from the current workspace (src/tenancy.py).
        settings = settings.model_copy(update={"project": project_for(conn, settings.project)})
        if panel_version == CUSTOM_PANEL:
            if custom_prompts is None:
                if not prompt_ids:
                    raise ValueError("Custom runs need questions or stored prompt_ids")
                custom_prompts = load_db_prompts(conn, prompt_ids)
            sync_prompts(conn, custom_prompts, CUSTOM_PANEL)
        else:
            sync_prompts(conn, load_panel(panel_path(panel_version)), panel_version)
        inp = DiscoveryInput(panel_version=panel_version, providers=providers, repeats=repeats,
                             limit=limit, prompt_ids=prompt_ids, run_type=run_type,
                             custom_prompts=custom_prompts)  # fmt: skip
        out = run_discovery(inp, settings, PostgresRunRepository(conn), on_progress=on_progress)
    return out.run_ids


def diagnose_run(
    run_id: str, label_sentiment: bool = False, accuracy: bool = False, ref_version: str = "v1"
) -> dict[str, Any]:
    settings = get_settings()
    with get_conn() as conn:
        sync_reference(conn, ref_version)
        repo = PostgresDiagnosticsRepository(conn)
        out = diagnose(DiagnoseInput(run_id=run_id), repo).model_dump()
        if label_sentiment:
            out["labelled"] = classify_mentions(
                ClassifyInput(run_id=run_id), settings, repo
            ).n_classified
        if accuracy and repo.load_facts():
            out["accuracy_checks"] = check_accuracy(
                AccuracyInput(run_id=run_id), settings, repo
            ).n_checks
    return out


def opportunities_for(run_id: str) -> list[tuple[str, float]]:
    with get_conn() as conn:
        repo = PostgresOpportunityRepository(conn)
        out = find_opportunities(OpportunityInput(run_id=run_id), repo)
        rows = conn.execute(
            "SELECT opportunity_id::text, priority_score::float FROM opportunities "
            "WHERE opportunity_id = ANY(%s::uuid[])",
            (out.opportunity_ids,),
        ).fetchall()
    return [(r[0], r[1] or 0.0) for r in rows]


def draft_for(opportunity_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        out = draft_content(DraftInput(opportunity_id=opportunity_id), get_settings(),
                            PostgresCopilotRepository(conn))  # fmt: skip
    return {"variant_id": out.variant_id, "opportunity_id": out.opportunity_id,
            "title": out.title, "grounded": out.grounded}  # fmt: skip


def review(variant_id: str, status: str, reviewer: str, notes: str = "") -> None:
    with get_conn() as conn:
        review_variant(conn, variant_id, status, reviewer, notes)


def plan_experiment(variant_id: str | None, opportunity_id: str | None, baseline_run_id: str,
                    created_by: str = "user", design: str = "content_variant") -> str:  # fmt: skip
    with get_conn() as conn:
        return create_experiment(
            CreateExperimentInput(
                baseline_run_id=baseline_run_id,
                variant_id=variant_id,
                opportunity_id=opportunity_id,
                created_by=created_by,
                design=design,
            ),  # fmt: skip
            PostgresExperimentRepository(conn),
        )


def retest(experiment_id: str, repeats: int = 3):
    def _discover(panel: str, provider: str, prompt_ids: list[str], reps: int) -> str:
        return discover(panel, [provider], reps, prompt_ids=prompt_ids, run_type="retest")[0]

    def _diagnose(run_id: str) -> None:
        diagnose_run(run_id)

    with get_conn() as conn:
        return run_retest(RetestInput(experiment_id=experiment_id, repeats=repeats),
                          PostgresExperimentRepository(conn), _discover, _diagnose)  # fmt: skip


# ---------------------------------------------------------------- live analysis after every round

HIGH_PRIORITY_GAP = 30.0  # gaps at or above this priority (0-100) are pushed as gap.found


def analyse_run(
    run_id: str,
    label_sentiment: bool = True,
    on_stage: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Everything that should happen as soon as a round's answers are stored:
    parse and measure -> label sentiment -> find gaps -> write source-gap briefs ->
    retrain the live model and save the insight report -> notify webhooks.

    Measuring must succeed; every later step logs its own failure and the chain continues, so
    one missing key or quota error never loses the rest of the analysis."""
    from src.diagnostics.classifier import labeller
    from src.insights import InsightInput, analyse
    from src.insights.briefs import brief_for
    from src.insights.repository import PostgresInsightRepository
    from src.integrations import webhooks
    from src.tenancy import current_workspace

    def stage(name: str) -> None:
        if on_stage:
            on_stage(name)

    settings = get_settings()
    out: dict[str, Any] = {"run_id": run_id, "errors": {}}
    stage("measuring")
    out["diagnose"] = diagnose_run(run_id)

    if label_sentiment and labeller(settings):
        stage("sentiment")
        try:
            with get_conn() as conn:
                res = classify_mentions(ClassifyInput(run_id=run_id), settings,
                                        PostgresDiagnosticsRepository(conn))  # fmt: skip
            out["labelled"], out["label_failed"] = res.n_classified, res.n_failed
        except Exception as exc:
            logger.exception("Sentiment labelling failed for run %s", run_id)
            out["errors"]["sentiment"] = str(exc)[:300]

    stage("gaps")
    opps: list[tuple[str, float]] = []
    try:
        opps = opportunities_for(run_id)
    except Exception as exc:
        logger.exception("Gap finding failed for run %s", run_id)
        out["errors"]["gaps"] = str(exc)[:300]
    out["n_gaps"] = len(opps)

    stage("briefs")
    n_briefs = 0
    with get_conn() as conn:
        for oid, _ in opps:
            try:
                brief_for(conn, oid)
                n_briefs += 1
            except Exception as exc:
                conn.rollback()
                logger.exception("Brief failed for opportunity %s", oid)
                out["errors"]["briefs"] = str(exc)[:300]
    out["n_briefs"] = n_briefs

    stage("insights")
    report = None
    try:
        with get_conn() as conn:
            report = analyse(InsightInput(run_id=run_id), PostgresInsightRepository(conn))
        out["report_id"] = report.report_id
        out["n_insights"] = len(report.insights)
        out["model_status"] = report.model.status
    except Exception as exc:
        logger.exception("Insights failed for run %s", run_id)
        out["errors"]["insights"] = str(exc)[:300]

    if report is not None:
        try:
            with get_conn() as conn:
                ws = current_workspace()
                webhooks.dispatch(conn, "insights.ready", {
                    "run_id": run_id, "report_id": report.report_id,
                    "headline": report.headline,
                    "top_insights": [{"severity": i.severity, "title": i.title,
                                      "detail": i.detail} for i in report.insights[:5]],
                }, workspace_id=ws)  # fmt: skip
                urgent = [oid for oid, p in opps if p >= HIGH_PRIORITY_GAP]
                if urgent:
                    rows = conn.execute(
                        "SELECT opportunity_id::text, title, gap_type, category, "
                        "priority_score::float FROM opportunities "
                        "WHERE opportunity_id = ANY(%s::uuid[])",
                        (urgent,),
                    ).fetchall()
                    webhooks.dispatch(conn, "gap.found", {"run_id": run_id, "gaps": [
                        {"opportunity_id": r[0], "title": r[1], "gap_type": r[2],
                         "category": r[3], "priority": r[4]} for r in rows]},
                        workspace_id=ws)  # fmt: skip
        except Exception as exc:
            logger.exception("Webhook dispatch failed for run %s", run_id)
            out["errors"]["webhooks"] = str(exc)[:300]
    return out


def keyed_providers(settings: Settings, names: list[str] | None = None) -> list[str]:
    """Enabled engines of the current workspace that have an API key (optionally only `names`)."""
    from src.discovery.providers import get_api_key

    with get_conn() as conn:
        project = project_for(conn, settings.project)
    keyed = [p.name for p in project.providers if p.enabled and get_api_key(settings, p.name)]
    return [p for p in (names or keyed) if p in keyed]


def run_pulse(
    schedule_id: str | None,
    panel_version: str,
    providers: list[str] | None,
    repeats: int,
    progress: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """One pulse: ask the panel on every keyed engine, analyse each round, save the digest,
    notify webhooks. Used by the scheduler and by "Run now"."""
    from psycopg.types.json import Jsonb

    from src.automation.schedule import finish
    from src.integrations import webhooks
    from src.tenancy import current_workspace

    settings = get_settings()
    report = progress or (lambda _p: None)
    chosen = keyed_providers(settings, providers)
    run_ids: list[str] = []
    analyses: list[dict[str, Any]] = []
    status, error = "completed", None
    try:
        if not chosen:
            raise RuntimeError("No engine has an API key; add one in .env.")

        def on_progress(provider: str, done: int, total: int) -> None:
            report({"stage": "asking", "provider": provider, "done": done, "total": total})

        run_ids = discover(panel_version, chosen, repeats, run_type="baseline",
                           on_progress=on_progress)  # fmt: skip
        for i, rid in enumerate(run_ids, 1):
            report({"stage": "analysing", "done": i, "total": len(run_ids)})
            analyses.append(analyse_run(rid))
        if any(a["errors"] for a in analyses):
            status = "partial"
    except Exception as exc:
        logger.exception("Pulse failed")
        status, error = "failed", f"{type(exc).__name__}: {exc}"[:500]

    report_ids = [a["report_id"] for a in analyses if a.get("report_id")]
    with get_conn() as conn:
        headlines = [r[0] for r in conn.execute(
            "SELECT headline FROM insight_reports WHERE report_id = ANY(%s::uuid[])",
            (report_ids,)).fetchall()]  # fmt: skip
        summary = {"engines": chosen, "rounds": len(run_ids), "headlines": headlines,
                   "gaps": sum(a.get("n_gaps", 0) for a in analyses),
                   "insights": sum(a.get("n_insights", 0) for a in analyses)}  # fmt: skip
        pulse_id = conn.execute(
            "INSERT INTO pulse_reports (schedule_id, run_ids, report_ids, summary, status, error) "
            "VALUES (%s, %s::uuid[], %s::uuid[], %s, %s, %s) RETURNING pulse_id::text",
            (schedule_id, run_ids, report_ids, Jsonb(summary), status, error),
        ).fetchone()[0]
        conn.commit()
        if schedule_id:
            finish(conn, schedule_id, status, error)
        try:
            webhooks.dispatch(conn, "pulse.completed", {"pulse_id": pulse_id, "status": status,
                                                        **summary},
                              workspace_id=current_workspace())  # fmt: skip
        except Exception:
            logger.exception("pulse.completed webhook failed")
    if status == "failed":
        raise RuntimeError(error or "Pulse failed")
    return {"pulse_id": pulse_id, "status": status, "run_ids": run_ids, **summary}
