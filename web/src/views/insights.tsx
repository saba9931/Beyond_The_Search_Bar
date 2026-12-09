"use client";

import { Brain, RefreshCcw, Sparkles } from "lucide-react";
import { useState } from "react";

import { Empty, ErrorNote, JobBar, Loading, PageHeader, Panel } from "@/components/bits";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useApi, useJob } from "@/hooks/use-api";
import type { FactorEffect, Insight, InsightReport, InsightReportRow, SentimentMix, Severity } from "@/lib/api";
import { brandColor, sortBrands } from "@/lib/brands";
import { humanise, pct, providerLabel, when } from "@/lib/format";
import { cn } from "@/lib/utils";

const SEVERITY: Record<Severity, { label: string; color: string }> = {
  high: { label: "Act now", color: "var(--loss)" },
  medium: { label: "Worth a look", color: "#e0a63a" },
  low: { label: "Good news", color: "var(--gain)" },
  info: { label: "Note", color: "var(--muted-foreground)" },
};

export function SeverityDot({ severity }: { severity: Severity }) {
  const s = SEVERITY[severity];
  return (
    <span
      title={s.label}
      className="mt-1.5 inline-block size-2.5 shrink-0 rounded-full"
      style={{ background: s.color, boxShadow: `0 0 10px ${s.color}` }}
    />
  );
}

/** Findings, most severe first. `compact` shows titles only (used on the overview). */
export function InsightList({ items, compact }: { items: Insight[]; compact?: boolean }) {
  const [open, setOpen] = useState<number | null>(null);
  if (!items.length) return <Empty title="Nothing stands out">This round looks like the last one.</Empty>;
  return (
    <ul className="space-y-2">
      {items.map((i, k) => (
        <li key={k} className="rounded-lg border bg-card/40 px-4 py-3">
          <button
            type="button"
            className="flex w-full items-start gap-3 text-left"
            onClick={() => !compact && setOpen(open === k ? null : k)}
            aria-expanded={compact ? undefined : open === k}
          >
            <SeverityDot severity={i.severity} />
            <span className="min-w-0 flex-1">
              <span className="block font-medium leading-snug">{i.title}</span>
              {!compact && (
                <span className="mt-0.5 block text-xs text-muted-foreground">
                  {SEVERITY[i.severity].label} · {humanise(i.kind)}
                  {i.evidence_response_ids.length ? ` · ${i.evidence_response_ids.length} answers behind it` : ""}
                </span>
              )}
            </span>
          </button>
          {!compact && open === k && <p className="mt-2 pl-5.5 text-sm leading-relaxed text-muted-foreground">{i.detail}</p>}
        </li>
      ))}
    </ul>
  );
}

function Rates({ report }: { report: InsightReport }) {
  const brands = sortBrands(Object.keys(report.headline.rates).map((brand) => ({ brand }))).map((b) => b.brand);
  return (
    <div className="space-y-3">
      {brands.map((b, i) => {
        const v = report.headline.rates[b];
        return (
          <div key={b} className="grid grid-cols-[120px_1fr_48px] items-center gap-3 text-sm">
            <span className={cn("truncate", b === report.headline.target && "font-semibold")}>{b}</span>
            <span className="h-2.5 overflow-hidden rounded-full bg-muted">
              <span
                className="grow block h-full rounded-full"
                style={{ width: `${Math.round((v ?? 0) * 100)}%`, background: brandColor(b, i) }}
              />
            </span>
            <span className="num text-right">{pct(v)}</span>
          </div>
        );
      })}
      <p className="text-xs text-muted-foreground">
        Share of {report.headline.n} answers naming each brand on {providerLabel(report.provider)}.
      </p>
    </div>
  );
}

function Drivers({ items, overall }: { items: FactorEffect[]; overall: number }) {
  if (!items.length) return <p className="text-sm text-muted-foreground">Not enough answers per group yet.</p>;
  return (
    <ul className="space-y-2.5">
      {items.slice(0, 8).map((d) => {
        const up = d.rate >= overall;
        return (
          <li key={`${d.factor}-${d.level}`} className="grid grid-cols-[1fr_110px_44px] items-center gap-3 text-sm">
            <span className="truncate">
              <span className="text-muted-foreground">{humanise(d.factor)}:</span> {humanise(d.level)}
            </span>
            <span className="relative h-2 rounded-full bg-muted">
              <span
                className="absolute inset-y-0 rounded-full"
                style={{
                  left: `${Math.round((d.ci_low ?? d.rate) * 100)}%`,
                  width: `${Math.max(2, Math.round(((d.ci_high ?? d.rate) - (d.ci_low ?? d.rate)) * 100))}%`,
                  background: up ? "var(--gain)" : "var(--loss)",
                  opacity: 0.45,
                }}
              />
              <span
                className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full"
                style={{ left: `${Math.round(d.rate * 100)}%`, background: up ? "var(--gain)" : "var(--loss)" }}
              />
              <span className="absolute inset-y-[-3px] w-px bg-foreground/40" style={{ left: `${Math.round(overall * 100)}%` }} />
            </span>
            <span className="num text-right">{pct(d.rate)}</span>
          </li>
        );
      })}
      <li className="pt-1 text-xs text-muted-foreground">
        Dot: share naming the brand. Bar: 95% range. Line: overall {pct(overall)}. Associations, not proof of cause.
      </li>
    </ul>
  );
}

function Sentiment({ rows }: { rows: SentimentMix[] }) {
  const labelled = rows.filter((r) => r.labelled > 0);
  if (!labelled.length)
    return (
      <p className="text-sm text-muted-foreground">
        No mentions labelled yet. Labelling runs after each round when an OpenAI or Gemini key is set (free Gemini keys
        allow about 20 a day).
      </p>
    );
  const parts = [
    ["positive", "var(--gain)"],
    ["neutral", "var(--muted-foreground)"],
    ["mixed", "#e0a63a"],
    ["negative", "var(--loss)"],
  ] as const;
  return (
    <div className="space-y-3">
      {sortBrands(labelled).map((r) => (
        <div key={r.brand} className="grid grid-cols-[120px_1fr_70px] items-center gap-3 text-sm">
          <span className="truncate">{r.brand}</span>
          <span className="flex h-2.5 overflow-hidden rounded-full bg-muted">
            {parts.map(([k, c]) => (
              <span key={k} title={`${k}: ${r[k]}`} style={{ width: `${(r[k] / r.labelled) * 100}%`, background: c }} />
            ))}
          </span>
          <span className="num text-right text-xs text-muted-foreground">{r.labelled} labelled</span>
        </div>
      ))}
      <p className="flex flex-wrap gap-3 text-xs text-muted-foreground">
        {parts.map(([k, c]) => (
          <span key={k} className="inline-flex items-center gap-1.5">
            <span className="size-2 rounded-full" style={{ background: c }} />
            {k}
          </span>
        ))}
      </p>
    </div>
  );
}

export default function InsightsView() {
  const list = useApi<InsightReportRow[]>("/insights");
  const [pick, setPick] = useState<string>();
  const chosen = pick ?? list.data?.[0]?.report_id;
  const report = useApi<InsightReport>(chosen ? `/insights/${chosen}` : null);
  const rerun = useJob(() => {
    list.reload();
    report.reload();
  });
  const r = report.data;
  const model = r?.model;
  const overall = model && model.n_answers ? model.n_named / model.n_answers : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="What the AI answers say"
        lede="Every round is analysed the moment its answers arrive: what changed, where competitors lead, which sites the AI trusts, how the brand is described, and what the model learned from every answer so far."
        actions={
          <>
            {list.data && list.data.length > 0 && (
              <Select value={chosen} onValueChange={setPick}>
                <SelectTrigger className="w-[280px] max-w-full" aria-label="Round">
                  <SelectValue placeholder="Choose a round" />
                </SelectTrigger>
                <SelectContent>
                  {list.data.map((x) => (
                    <SelectItem key={x.report_id} value={x.report_id}>
                      {providerLabel(x.provider)} · {when(x.started_at)} · {x.n_insights} findings
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
            {r && (
              <Button
                variant="outline"
                disabled={rerun.busy}
                onClick={() => rerun.start("/jobs/analyse", { run_id: r.run_id }, "Analysis")}
              >
                <RefreshCcw className="size-4" /> Re-analyse
              </Button>
            )}
          </>
        }
      />
      <JobBar job={rerun.job} />
      {list.error && <ErrorNote message={list.error} />}
      {list.loading && !list.data && <Loading rows={3} />}
      {list.data && !list.data.length && (
        <Empty title="No analysed rounds yet">
          Ask the AI engines a round of questions (Ask AI), or turn on the weekly pulse in Automation. Each round is
          analysed automatically.
        </Empty>
      )}
      {report.error && <ErrorNote message={report.error} />}
      {r && model && (
        <div className="grid gap-5 lg:grid-cols-[1.35fr_1fr]">
          <Panel
            title="Findings"
            note={`${r.n_answers} answers this round · ${r.n_answers_all} stored in total · click a finding for detail`}
          >
            <InsightList items={r.insights} />
          </Panel>
          <div className="space-y-5">
            <Panel title="Named in answers">
              <Rates report={r} />
            </Panel>
            <Panel
              title="Visibility model"
              note={model.reason}
              action={
                <span
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs",
                    model.status === "trained" ? "border-gain/40 text-gain" : "text-muted-foreground",
                  )}
                >
                  {model.status === "trained" ? <Brain className="size-3.5" /> : <Sparkles className="size-3.5" />}
                  {model.status === "trained" ? `Trained · ${model.chosen}` : model.status === "descriptive" ? "Learning" : "No data"}
                </span>
              }
            >
              <p className="mb-4 text-xs text-muted-foreground">
                Learned from {model.n_answers} answers to {model.n_questions} questions; the brand was named in{" "}
                {model.n_named}.
              </p>
              <Drivers items={model.drivers} overall={overall} />
            </Panel>
          </div>
          {!!model.near_misses?.length && (
            <Panel title="Closest wins" note="Questions where the brand is usually named but was missed this round.">
              <ul className="space-y-2 text-sm">
                {model.near_misses.slice(0, 6).map((m) => (
                  <li key={m.prompt_id} className="flex items-start justify-between gap-4 border-b pb-2 last:border-0">
                    <span>“{m.prompt_text}”</span>
                    <span className="num shrink-0 text-xs text-muted-foreground">
                      expected {pct(m.expected)} · got {pct(m.observed)}
                    </span>
                  </li>
                ))}
              </ul>
            </Panel>
          )}
          <Panel title="How each brand is described" note="Tone of the sentences that name each brand.">
            <Sentiment rows={r.sentiment} />
          </Panel>
        </div>
      )}
    </div>
  );
}
