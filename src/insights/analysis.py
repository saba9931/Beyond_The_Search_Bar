"""Rule-based findings for one round. Pure functions over a RunSnapshot: no database, no API.

Every finding carries the response ids it rests on, so the dashboard can show the answers.
Thresholds are named constants; changing one is a versioned change (ENGINE_VERSION).
"""

from __future__ import annotations

from collections import Counter, defaultdict

from src.common.stats import two_proportion_z, wilson_ci
from src.insights.models import AnswerRow, BrandRate, Insight, RunSnapshot, SentimentMix

SIGNIFICANT_P = 0.05  # change between rounds counted as real below this p-value
LEAD_GAP = 0.15  # competitor ahead by at least 15 points in a category
MIN_CATEGORY_ANSWERS = 4  # fewer answers than this in a category: no category finding
MIN_LABELLED = 5  # sentiment findings need at least this many labelled mentions
NEGATIVE_SHARE = 0.2  # negative + mixed share that triggers a sentiment finding
ERROR_SHARE = 0.2  # failed answers share that triggers a data-quality finding
SMALL_ROUND = 20  # rounds smaller than this get a "read with care" note
MAX_EVIDENCE = 25


def ok_answers(answers: list[AnswerRow]) -> list[AnswerRow]:
    return [a for a in answers if a.ok]


def brand_rates(answers: list[AnswerRow], brands: list[str]) -> dict[str, BrandRate]:
    ok = ok_answers(answers)
    return {
        b: BrandRate(brand=b, n=len(ok), named=sum(1 for a in ok if a.named.get(b))) for b in brands
    }


def headline(s: RunSnapshot) -> dict:
    """Target and leader for the round, with every brand's mention rate."""
    per_brand = brand_rates(s.answers, s.brands)
    rates = {b: (r.named / r.n if r.n else None) for b, r in per_brand.items()}
    known = {b: v for b, v in rates.items() if v is not None}
    leader = max(known, key=lambda b: known[b]) if known else None
    return {"provider": s.provider, "target": s.target, "target_rate": rates.get(s.target),
            "leader": leader, "leader_rate": known.get(leader) if leader else None,
            "rates": rates, "n": len(ok_answers(s.answers))}  # fmt: skip


def _pct(x: float) -> str:
    return f"{round(x * 100)}%"


def visibility_changes(s: RunSnapshot) -> list[Insight]:
    """Each brand's mention rate against the previous comparable round, tested for noise."""
    if not s.previous:
        return []
    now = brand_rates(s.answers, s.brands)
    out: list[Insight] = []
    for prev in s.previous:
        cur = now.get(prev.brand)
        if not cur or not cur.n or not prev.n:
            continue
        r_now, r_prev = cur.named / cur.n, prev.named / prev.n
        z, p = two_proportion_z(cur.named, cur.n, prev.named, prev.n)
        delta = r_now - r_prev
        real = p is not None and p < SIGNIFICANT_P
        if not real and prev.brand != s.target:
            continue
        up = delta > 0
        if real:
            sev = "high" if prev.brand == s.target and not up else "medium"
            title = f"{prev.brand} {'rose' if up else 'fell'} from {_pct(r_prev)} to {_pct(r_now)}"
            detail = (
                f"Change of {delta * 100:+.1f} points since the last round on {s.provider} "
                f"(p = {p:.3f}), larger than normal round-to-round noise."
            )
        else:
            sev = "info"
            title = f"{prev.brand} steady at {_pct(r_now)}"
            detail = (
                f"Moved {delta * 100:+.1f} points since the last round on {s.provider}, "
                "within normal round-to-round noise."
            )
        out.append(
            Insight(
                kind="visibility_change",
                severity=sev,
                title=title,
                detail=detail,
                brand=prev.brand,
                value=delta,
                data={
                    "now": r_now,
                    "previous": r_prev,
                    "p_value": p,
                    "z": z,
                    "n_now": cur.n,
                    "n_previous": prev.n,
                    "previous_run_id": s.previous_run_id,
                },  # fmt: skip
            )
        )
    return out


def competitor_leads(s: RunSnapshot) -> list[Insight]:
    """Categories where a competitor is named much more often than the target."""
    by_cat: dict[str, list[AnswerRow]] = defaultdict(list)
    for a in ok_answers(s.answers):
        by_cat[a.category].append(a)
    out: list[Insight] = []
    for cat, rows in sorted(by_cat.items()):
        n = len(rows)
        if n < MIN_CATEGORY_ANSWERS:
            continue
        mine = sum(1 for a in rows if a.named.get(s.target)) / n
        best = max(
            ((b, sum(1 for a in rows if a.named.get(b)) / n) for b in s.brands if b != s.target),
            key=lambda t: t[1],
            default=None,
        )
        if not best or best[1] - mine < LEAD_GAP:
            continue
        comp, theirs = best
        evidence = [a.response_id for a in rows if a.named.get(comp) and not a.named.get(s.target)]
        gap = theirs - mine
        out.append(
            Insight(
                kind="competitor_lead",
                severity="high" if gap >= 0.3 else "medium",
                title=f"{comp} leads in {cat.replace('_', ' ')}: {_pct(theirs)} vs {_pct(mine)}",
                detail=(
                    f"In {n} answers about {cat.replace('_', ' ')}, {comp} is named in "
                    f"{_pct(theirs)} and {s.target} in {_pct(mine)}. "
                    f"{len(evidence)} answers name {comp} without {s.target}."
                ),
                brand=comp,
                category=cat,
                value=gap,
                evidence_response_ids=evidence[:MAX_EVIDENCE],
                data={"n": n, "target_rate": mine, "competitor_rate": theirs},
            )
        )
    return out


def source_gaps(s: RunSnapshot) -> list[Insight]:
    """Websites the AI cites in the answers that leave the target out."""
    missing = {
        a.response_id
        for a in ok_answers(s.answers)
        if not a.named.get(s.target) and any(a.named.get(b) for b in s.brands if b != s.target)
    }
    if not missing:
        return []
    counts: Counter[str] = Counter()
    kinds: dict[str, str | None] = {}
    for c in s.citations:
        if c.response_id in missing and c.owner_brand != s.target:
            counts[c.domain] += 1
            kinds[c.domain] = c.domain_type
    if not counts:
        return []
    top = counts.most_common(3)
    total = sum(counts.values())
    names = ", ".join(f"{d} ({n})" for d, n in top)
    return [
        Insight(
            kind="source_gap",
            severity="medium",
            title=f"When {s.target} is left out, the AI leans on {top[0][0]}",
            detail=(
                f"Across {len(missing)} answers naming a competitor but not {s.target}, the most "
                f"cited sites are {names}. Being present on these sources, or publishing pages "
                "that answer the same questions, is the most direct route back into the answer."
            ),
            brand=s.target,
            value=top[0][1] / total,
            evidence_response_ids=sorted(missing)[:MAX_EVIDENCE],
            data={
                "domains": [
                    {"domain": d, "citations": n, "type": kinds.get(d)}
                    for d, n in counts.most_common(10)
                ],
                "n_answers": len(missing),
            },  # fmt: skip
        )
    ]


def sentiment_mix(s: RunSnapshot) -> list[SentimentMix]:
    out = []
    for b in s.brands:
        named = [a for a in ok_answers(s.answers) if a.named.get(b)]
        labels = Counter(a.sentiment.get(b) for a in named if a.sentiment.get(b))
        out.append(
            SentimentMix(
                brand=b,
                named=len(named),
                labelled=sum(labels.values()),
                positive=labels.get("positive", 0),
                neutral=labels.get("neutral", 0),
                negative=labels.get("negative", 0),
                mixed=labels.get("mixed", 0),
            )
        )
    return out


def sentiment_findings(s: RunSnapshot, mix: list[SentimentMix]) -> list[Insight]:
    me = next((m for m in mix if m.brand == s.target), None)
    if not me or me.labelled < MIN_LABELLED:
        return []
    out: list[Insight] = []
    bad = (me.negative + me.mixed) / me.labelled
    pos = me.positive / me.labelled
    if bad >= NEGATIVE_SHARE:
        evidence = [
            a.response_id
            for a in ok_answers(s.answers)
            if a.sentiment.get(s.target) in {"negative", "mixed"}
        ]
        out.append(
            Insight(
                kind="sentiment",
                severity="high",
                title=f"{_pct(bad)} of mentions of {s.target} are negative or mixed",
                detail=(
                    f"Of {me.labelled} labelled mentions, {me.negative} are negative and "
                    f"{me.mixed} mixed. Read these answers to find the complaint behind them."
                ),
                brand=s.target,
                value=bad,
                evidence_response_ids=evidence[:MAX_EVIDENCE],
            )
        )
    rivals = [m for m in mix if m.brand != s.target and m.labelled >= MIN_LABELLED]
    best = max(rivals, key=lambda m: m.positive / m.labelled, default=None)
    if best and best.positive / best.labelled - pos >= LEAD_GAP:
        out.append(
            Insight(
                kind="sentiment",
                severity="medium",
                title=f"{best.brand} is described more warmly",
                detail=(
                    f"{_pct(best.positive / best.labelled)} of {best.brand}'s mentions are "
                    f"positive, against {_pct(pos)} for {s.target}."
                ),
                brand=best.brand,
                value=best.positive / best.labelled - pos,
            )
        )
    return out


def data_quality(s: RunSnapshot) -> list[Insight]:
    n = len(s.answers)
    ok = len(ok_answers(s.answers))
    out: list[Insight] = []
    if n and (n - ok) / n >= ERROR_SHARE:
        out.append(
            Insight(
                kind="data_quality",
                severity="medium",
                title=f"{n - ok} of {n} questions got no answer",
                detail=(
                    f"{s.provider} returned errors for {_pct((n - ok) / n)} of the questions "
                    "(often a rate or quota limit). Figures for this round rest on fewer answers."
                ),
                value=(n - ok) / n,
            )
        )
    if 0 < ok < SMALL_ROUND:
        ci = wilson_ci(ok // 2, ok)  # widest case: a rate near 50%
        half = (ci[1] - ci[0]) / 2 if ci else None
        out.append(
            Insight(
                kind="data_quality",
                severity="info",
                title=f"Small round: {ok} answers",
                detail=(
                    "Rates from so few answers are uncertain by up to "
                    f"±{_pct(half) if half else 'a lot'} by chance alone. Repeat the questions "
                    "or ask more of them before acting on a single round."
                ),
                value=float(ok),
            )
        )
    return out
