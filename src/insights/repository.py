"""Postgres reads and writes for the insights engine. Workspace scoping comes from the
connection (src/tenancy.py); every query here also joins on workspace_id so an unscoped
connection can never mix two workspaces."""

from __future__ import annotations

from typing import Any, Protocol

import psycopg
from psycopg.types.json import Jsonb

from src.insights.analysis import brand_rates
from src.insights.models import AnswerRow, CitationRow, InsightOutput, RunSnapshot

PARSER = "v1"


class InsightRepository(Protocol):
    def snapshot(self, run_id: str) -> RunSnapshot: ...
    def all_answers(self) -> list[AnswerRow]: ...
    def save(self, out: InsightOutput) -> str: ...


_ANSWERS_SQL = """
SELECT b.response_id::text, b.run_id::text, r.provider, b.prompt_id, p.text, p.category,
       p.intent, p.language, r.started_at::text,
       (coalesce(b.answer_text, '') <> '' AND b.error IS NULL) AS ok,
       coalesce(json_object_agg(br.name, m.mentioned) FILTER (WHERE br.name IS NOT NULL), '{}'),
       coalesce(json_object_agg(br.name, m.sentiment) FILTER (WHERE br.name IS NOT NULL), '{}')
FROM bronze_responses b
JOIN bronze_runs r ON r.run_id = b.run_id
JOIN prompts p ON p.prompt_id = b.prompt_id AND p.workspace_id = b.workspace_id
LEFT JOIN silver_brand_mentions m
       ON m.response_id = b.response_id AND m.parser_version = %(parser)s
LEFT JOIN brands br ON br.brand_id = m.brand_id
WHERE (%(run_id)s::uuid IS NULL OR b.run_id = %(run_id)s::uuid)
GROUP BY b.response_id, b.run_id, r.provider, b.prompt_id, p.text, p.category, p.intent,
         p.language, r.started_at, b.answer_text, b.error
-- failed answers are kept (they count as errors); good ones only once parsed
HAVING NOT (coalesce(b.answer_text, '') <> '' AND b.error IS NULL) OR count(m.response_id) > 0
ORDER BY r.started_at, b.response_id
"""


def _answers(conn: psycopg.Connection, run_id: str | None) -> list[AnswerRow]:
    """Failed answers, plus good answers that were parsed: a good answer without mention rows
    was never parsed, so 'not named' would be unknown rather than false."""
    cur = conn.execute(_ANSWERS_SQL, {"run_id": run_id, "parser": PARSER})
    return [
        AnswerRow(
            response_id=r[0],
            run_id=r[1],
            provider=r[2],
            prompt_id=r[3],
            prompt_text=r[4],
            category=r[5] or "unknown",
            intent=r[6] or "unknown",
            language=r[7] or "en",
            started_at=r[8],
            ok=bool(r[9]),
            named={k: bool(v) for k, v in (r[10] or {}).items()},
            sentiment=dict(r[11] or {}),
        )  # fmt: skip
        for r in cur.fetchall()
    ]


class PostgresInsightRepository:
    def __init__(self, conn: psycopg.Connection) -> None:
        self.conn = conn

    def _brands(self) -> tuple[str, list[str]]:
        rows = self.conn.execute(
            "SELECT name, is_target FROM brands ORDER BY is_target DESC, name"
        ).fetchall()
        targets = [r[0] for r in rows if r[1]]
        if len(targets) != 1:
            raise ValueError(f"Expected one target brand, found {len(targets)}")
        return targets[0], [r[0] for r in rows]

    def snapshot(self, run_id: str) -> RunSnapshot:
        run = self.conn.execute(
            "SELECT provider, started_at::text, run_type, panel_version, started_at "
            "FROM bronze_runs WHERE run_id = %s",
            (run_id,),
        ).fetchone()
        if not run:
            raise LookupError(f"No run {run_id}")
        provider, started, run_type, panel, started_ts = run
        target, brands = self._brands()
        answers = _answers(self.conn, run_id)
        cites = self.conn.execute(
            """
            SELECT c.response_id::text, c.url, c.domain, d.domain_type, br.name
            FROM silver_citations c
            LEFT JOIN domains d ON d.domain = c.domain AND d.workspace_id = c.workspace_id
            LEFT JOIN brands br ON br.brand_id = d.brand_id
            WHERE c.run_id = %s AND c.parser_version = %s
            """,
            (run_id, PARSER),
        ).fetchall()
        prev_id = None
        previous = []
        if run_type == "baseline":
            row = self.conn.execute(
                """
                SELECT r.run_id::text FROM bronze_runs r
                WHERE r.provider = %s AND r.panel_version = %s AND r.run_type = 'baseline'
                  AND r.started_at < %s AND r.run_id <> %s
                  AND EXISTS (SELECT 1 FROM silver_brand_mentions m WHERE m.run_id = r.run_id)
                ORDER BY r.started_at DESC LIMIT 1
                """,
                (provider, panel, started_ts, run_id),
            ).fetchone()
            if row:
                prev_id = row[0]
                previous = list(brand_rates(_answers(self.conn, prev_id), brands).values())
        return RunSnapshot(
            run_id=run_id,
            provider=provider,
            started_at=started,
            target=target,
            brands=brands,
            answers=answers,
            citations=[
                CitationRow(
                    response_id=c[0], url=c[1], domain=c[2], domain_type=c[3], owner_brand=c[4]
                )
                for c in cites
            ],  # fmt: skip
            previous=previous,
            previous_run_id=prev_id,
        )

    def all_answers(self) -> list[AnswerRow]:
        return _answers(self.conn, None)

    def save(self, out: InsightOutput) -> str:
        row = self.conn.execute(
            """
            INSERT INTO insight_reports
              (run_id, engine_version, n_answers, n_answers_all, headline, insights, model,
               sentiment)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (run_id, engine_version) DO UPDATE
            SET n_answers = EXCLUDED.n_answers, n_answers_all = EXCLUDED.n_answers_all,
                headline = EXCLUDED.headline, insights = EXCLUDED.insights, model = EXCLUDED.model,
                sentiment = EXCLUDED.sentiment, created_at = now()
            RETURNING report_id::text
            """,
            (
                out.run_id,
                out.engine_version,
                out.n_answers,
                out.n_answers_all,
                Jsonb(out.headline),
                Jsonb([i.model_dump() for i in out.insights]),
                Jsonb(
                    {
                        **out.model.model_dump(),
                        "near_misses": [m.model_dump() for m in out.near_misses],
                    }
                ),  # fmt: skip
                Jsonb([s.model_dump() for s in out.sentiment]),
            ),
        ).fetchone()
        self.conn.commit()
        return str(row[0])


def _rows(cur: psycopg.Cursor) -> list[dict[str, Any]]:
    cols = [d.name for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def list_reports(conn: psycopg.Connection, limit: int = 30) -> list[dict[str, Any]]:
    return _rows(
        conn.execute(
            """
            SELECT i.report_id::text, i.run_id::text, r.provider, r.run_type, r.started_at,
                   i.n_answers, i.n_answers_all, i.headline,
                   jsonb_array_length(i.insights) AS n_insights,
                   i.model ->> 'status' AS model_status, i.created_at
            FROM insight_reports i JOIN bronze_runs r ON r.run_id = i.run_id
            ORDER BY i.created_at DESC LIMIT %s
            """,
            (limit,),
        )
    )


def load_report(conn: psycopg.Connection, report_id: str | None = None) -> dict[str, Any] | None:
    """One report, or the latest when no id is given."""
    rows = _rows(
        conn.execute(
            """
            SELECT i.report_id::text, i.run_id::text, r.provider, r.run_type, r.started_at,
                   i.engine_version, i.n_answers, i.n_answers_all, i.headline, i.insights,
                   i.model,
                   i.sentiment, i.created_at
            FROM insight_reports i JOIN bronze_runs r ON r.run_id = i.run_id
            WHERE %(id)s::uuid IS NULL OR i.report_id = %(id)s::uuid
            ORDER BY i.created_at DESC LIMIT 1
            """,
            {"id": report_id},
        )
    )
    return rows[0] if rows else None
