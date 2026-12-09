"use client";

import Link from "next/link";
import { ArrowRight, BarChart3, Brain, CalendarClock, Check, ChevronDown, MessagesSquare, ShieldCheck, Wrench } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import { Delta, ErrorNote, StatusPill } from "@/components/bits";
import { TrendArea } from "@/components/charts";
import { Explain, Term } from "@/components/help";
import { SignalOrbit } from "@/components/orbit";
import { ReportButton } from "@/components/report-button";
import { Heatmap } from "@/components/swatch";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useApi } from "@/hooks/use-api";
import type { HistoryRow, Overview, Status } from "@/lib/api";
import { BRAND_ORDER, brandColor } from "@/lib/brands";
import { humanise, ms, num, pct, providerLabel, usd, when } from "@/lib/format";
import { cn } from "@/lib/utils";
import { InsightList } from "@/views/insights";

// ---------- helpers ----------

/** Each engine's rows from its most recent round. */
function latestByProvider(history: HistoryRow[]) {
  const out = new Map<string, HistoryRow[]>();
  for (const p of new Set(history.map((h) => h.provider))) {
    const rows = history.filter((h) => h.provider === p);
    const last = rows.reduce((m, h) => (h.started_at > m ? h.started_at : m), "");
    out.set(p, rows.filter((h) => h.started_at === last));
  }
  return out;
}

/** Number that counts up once when it appears (skipped for people who prefer less motion). */
function CountUp({ value, format }: { value: number; format: (v: number) => string }) {
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let raf = 0;
    const start = performance.now();
    const tick = (t: number) => {
      const k = Math.min(1, (t - start) / 1100);
      el.textContent = format(value * (1 - Math.pow(1 - k, 3)));
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value, format]);
  return <span ref={ref}>{format(value)}</span>;
}

const asPct = (v: number) => `${Math.round(v * 100)}%`;
const asInt = (v: number) => `${Math.round(v)}`;
const asOf100 = (v: number) => `${Math.round(v * 100)}`;

const panel = "glass min-w-0 p-5 sm:p-6";

// ---------- the loop pipeline ----------

type Next = { step: number; title: string; href: string; action: string };

function nextStep(c: Record<string, number>, target: string): Next {
  if (!c.runs) return { step: 1, title: "Ask AI your first questions", href: "/ask", action: "Ask AI" };
  if (!c.opportunities) return { step: 2, title: `See where ${target} stands`, href: "/results", action: "See results" };
  if (!c.recs_approved)
    return { step: 3, title: `${c.opportunities} gap${c.opportunities === 1 ? "" : "s"} to review`, href: "/fix", action: "Review gaps" };
  if (!c.drafts) return { step: 3, title: "Draft content for the approved fixes", href: "/fix?tab=write", action: "Write content" };
  if (!c.drafts_approved)
    return { step: 3, title: `${c.drafts} draft${c.drafts === 1 ? "" : "s"} waiting for approval`, href: "/fix?tab=write", action: "Review drafts" };
  if (!c.experiments_done) return { step: 4, title: "Ask again and compare", href: "/check", action: "Re-test" };
  return { step: 4, title: "Loop complete: check accuracy", href: "/check?tab=accuracy", action: "Check accuracy" };
}

const LOOP = [
  { label: "Ask AI", icon: MessagesSquare, href: "/ask" },
  { label: "See results", icon: BarChart3, href: "/results" },
  { label: "Fix gaps", icon: Wrench, href: "/fix" },
  { label: "Check it worked", icon: ShieldCheck, href: "/check" },
];

/** The four steps as one circuit: done steps are lit, a pulse runs to the current step. */
function Pipeline({ next }: { next: Next }) {
  return (
    <section data-tour="next-step" className={cn(panel, "rise-in")} style={{ animationDelay: "120ms" }}>
      <div className="flex flex-col gap-6 lg:flex-row lg:items-center">
        <ol className="relative grid flex-1 grid-cols-4" aria-label={`Step ${next.step} of 4`}>
          <span aria-hidden className="absolute top-5 right-[12.5%] left-[12.5%] h-px bg-border" />
          <span
            aria-hidden
            className="absolute top-5 left-[12.5%] h-px overflow-hidden bg-[var(--signal)] shadow-[0_0_8px_var(--signal)]"
            style={{ width: `${((next.step - 1) / 3) * 75}%` }}
          >
            {next.step > 1 && <span className="pipe-pulse" />}
          </span>
          {LOOP.map((s, i) => {
            const n = i + 1;
            const done = n < next.step;
            const now = n === next.step;
            return (
              <li key={s.label} className="relative flex flex-col items-center gap-2 text-center">
                <Link
                  href={s.href}
                  aria-current={now ? "step" : undefined}
                  className={cn(
                    "relative z-10 grid size-10 place-items-center rounded-full border transition-colors",
                    "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                    done && "border-[var(--signal)] bg-[var(--signal)] text-white dark:text-[#070b16]",
                    now && "halo border-[var(--signal)] bg-card text-[var(--signal)]",
                    !done && !now && "bg-card text-muted-foreground hover:text-foreground",
                  )}
                >
                  {done ? <Check className="size-4" /> : <s.icon className="size-4" />}
                </Link>
                <span className={cn("text-xs sm:text-sm", now ? "font-medium" : "text-muted-foreground")}>{s.label}</span>
              </li>
            );
          })}
        </ol>
        <div className="flex items-center gap-4 border-t pt-5 lg:w-[340px] lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
          <p className="min-w-0 flex-1">
            <span className="block text-xs text-muted-foreground">Next</span>
            <span className="block font-medium leading-snug">{next.title}</span>
          </p>
          <Button asChild className="btn-signal h-9 border-0 px-4" hint={`Opens step ${next.step}: ${LOOP[next.step - 1].label}.`}>
            <Link href={next.href}>
              {next.action} <ArrowRight />
            </Link>
          </Button>
        </div>
      </div>
    </section>
  );
}

// ---------- hero readouts ----------

function Sparkline({ values, color }: { values: number[]; color: string }) {
  if (values.length < 2) return null;
  const w = 72;
  const h = 22;
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * w},${h - v * h}`).join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="h-[22px] w-[72px] overflow-visible" aria-hidden>
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.75" strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={w} cy={h - values[values.length - 1] * h} r="2.5" fill={color} />
    </svg>
  );
}

function Readout({ label, term, value, foot }: { label: string; term: string; value: React.ReactNode; foot?: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <p className="text-xs text-muted-foreground">
        <Term term={term}>{label}</Term>
      </p>
      <p className="num mt-1 font-[family-name:var(--font-sora)] text-2xl font-semibold leading-none">{value}</p>
      {foot && <div className="mt-1.5 flex h-[22px] items-center">{foot}</div>}
    </div>
  );
}

function EnginePicker({ providers, ep, onPick }: { providers: string[]; ep: string; onPick: (p: string) => void }) {
  if (providers.length < 2) return null;
  return (
    <div className="inline-flex rounded-full border bg-card/60 p-1 backdrop-blur" role="group" aria-label="Choose an AI engine">
      {providers.map((p) => (
        <button
          key={p}
          type="button"
          aria-pressed={p === ep}
          onClick={() => onPick(p)}
          className={cn(
            "rounded-full px-3.5 py-1.5 text-sm transition-all",
            "focus-visible:outline-2 focus-visible:outline-ring",
            p === ep
              ? "bg-[var(--signal)] text-white shadow-[0_0_16px_var(--glow)] dark:text-[#070b16]"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {providerLabel(p)}
        </button>
      ))}
    </div>
  );
}

// ---------- brand race ----------

type Metric = "mention_rate" | "share_of_voice";

function BrandRace({ rows, brands, target }: { rows: HistoryRow[]; brands: string[]; target: string }) {
  const [metric, setMetric] = useState<Metric>("mention_rate");
  const list = rows
    .map((r) => ({ ...r, color: brandColor(r.brand, brands.indexOf(r.brand)), v: r[metric] ?? 0 }))
    .sort((a, b) => b.v - a.v);
  const max = Math.max(...list.map((r) => r.v), 0.01);
  return (
    <section className={cn(panel, "rise-in")} style={{ animationDelay: "180ms" }}>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">Who AI recommends</h2>
        <div className="inline-flex rounded-full border p-0.5 text-xs" role="group" aria-label="Measure">
          {(
            [
              ["mention_rate", "Named"],
              ["share_of_voice", "Share of voice"],
            ] as const
          ).map(([m, label]) => (
            <button
              key={m}
              type="button"
              aria-pressed={metric === m}
              onClick={() => setMetric(m)}
              className={cn(
                "rounded-full px-3 py-1 transition-colors focus-visible:outline-2 focus-visible:outline-ring",
                metric === m ? "bg-foreground text-background" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <ol className="space-y-4">
        {list.map((r, i) => (
          <li key={r.brand} className="grid grid-cols-[1.5rem_minmax(0,8.5rem)_1fr_3.25rem] items-center gap-3">
            <span className="num text-sm text-muted-foreground">{i + 1}</span>
            <span className={cn("truncate text-sm", r.brand === target && "font-semibold")}>
              {r.brand}
              {r.brand === target && <span className="ml-1.5 rounded-full border px-1.5 text-[0.65rem] font-normal text-muted-foreground">you</span>}
            </span>
            <span className="relative h-3 overflow-hidden rounded-full bg-muted">
              <span
                key={metric}
                className="grow absolute inset-y-0 left-0 rounded-full"
                style={{
                  width: `${(r.v / max) * 100}%`,
                  background: `linear-gradient(90deg, color-mix(in oklch, ${r.color} 55%, transparent), ${r.color})`,
                  boxShadow: `0 0 14px color-mix(in oklch, ${r.color} 60%, transparent)`,
                  animationDelay: `${i * 90}ms`,
                }}
              />
            </span>
            <span className="num text-right text-sm font-medium">{pct(r.v)}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

// ---------- engine gauges ----------

function Gauge({ value, color }: { value: number; color: string }) {
  const r = 26;
  const len = 2 * Math.PI * r;
  return (
    <svg viewBox="0 0 64 64" className="size-16 -rotate-90" aria-hidden>
      <circle cx="32" cy="32" r={r} fill="none" stroke="var(--muted)" strokeWidth="6" />
      <circle
        cx="32"
        cy="32"
        r={r}
        fill="none"
        stroke={color}
        strokeWidth="6"
        strokeLinecap="round"
        strokeDasharray={len}
        strokeDashoffset={len * (1 - value)}
        style={{ transition: "stroke-dashoffset 1s cubic-bezier(0.2,0.8,0.2,1)", filter: `drop-shadow(0 0 4px ${color})` }}
      />
    </svg>
  );
}

// ---------- page ----------

/** The newest automatic analysis and the pulse schedule, straight from every round. */
function LiveStrip({ data }: { data: Overview }) {
  const ins = data.insights;
  const pulse = data.last_pulse;
  const sched = data.schedule;
  return (
    <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
      <section className="glass rise-in p-5" style={{ animationDelay: "180ms" }}>
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Brain className="size-4 text-[var(--glint)]" /> Latest AI insights
          </h2>
          <Button asChild variant="ghost" size="sm">
            <Link href="/insights">
              Open <ArrowRight />
            </Link>
          </Button>
        </div>
        {ins ? (
          <>
            <p className="mb-3 text-xs text-muted-foreground">
              {providerLabel(ins.headline.provider)} round, {when(ins.created_at)} · {ins.n_answers} answers ·{" "}
              {ins.headline.target} named in {pct(ins.headline.target_rate)}
              {ins.headline.leader && ins.headline.leader !== ins.headline.target
                ? `, ${ins.headline.leader} leads with ${pct(ins.headline.leader_rate)}`
                : ""}
            </p>
            <InsightList items={ins.top} compact />
          </>
        ) : (
          <p className="rounded-xl border border-dashed px-4 py-8 text-center text-sm text-muted-foreground">
            Findings appear here after the next round is asked: every round is analysed automatically.
          </p>
        )}
      </section>
      <section className="glass rise-in p-5" style={{ animationDelay: "220ms" }}>
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <CalendarClock className="size-4 text-[var(--signal)]" /> Pulse
          </h2>
          <Button asChild variant="ghost" size="sm">
            <Link href="/automation">
              Manage <ArrowRight />
            </Link>
          </Button>
        </div>
        {sched?.enabled ? (
          <p className="text-sm">
            <span className="live-dot mr-2 inline-block size-2 rounded-full bg-[var(--gain)]" />
            Next run {when(sched.next_run_at)}
          </p>
        ) : (
          <p className="text-sm text-muted-foreground">No pulse scheduled. Turn one on to track the brand every week.</p>
        )}
        {pulse && (
          <div className="mt-4 rounded-lg border p-3 text-sm">
            <div className="flex items-center gap-2">
              <StatusPill status={pulse.status} />
              <span className="text-muted-foreground">{when(pulse.created_at)}</span>
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              {pulse.summary.rounds ?? 0} rounds · {pulse.summary.insights ?? 0} findings · {pulse.summary.gaps ?? 0} gaps
            </p>
          </div>
        )}
      </section>
    </div>
  );
}

function OverviewSkeleton() {
  return (
    <div className="space-y-6" aria-busy>
      <div className="grid gap-8 lg:grid-cols-[1fr_420px]">
        <div className="space-y-4 pt-6">
          <Skeleton className="h-4 w-40" />
          <Skeleton className="h-12 w-full max-w-xl" />
          <Skeleton className="h-12 w-2/3" />
          <Skeleton className="h-9 w-64 rounded-full" />
        </div>
        <Skeleton className="mx-auto aspect-square w-full max-w-[420px] rounded-full" />
      </div>
      <Skeleton className="h-28 w-full rounded-2xl" />
    </div>
  );
}

export default function OverviewPage() {
  const { data, error, loading } = useApi<Overview>("/overview");
  const { data: status } = useApi<Status>("/status");
  const [engine, setEngine] = useState<string>();

  const latest = useMemo(() => latestByProvider(data?.history ?? []), [data]);
  const target = status?.project.target ?? "";
  const brands = useMemo(() => {
    const seen = new Set((data?.history ?? []).map((h) => h.brand));
    const known = [target, ...BRAND_ORDER].filter((b, i, a) => b && seen.has(b) && a.indexOf(b) === i);
    return known.concat([...seen].filter((b) => !known.includes(b)).sort());
  }, [data, target]);

  if (error) return <ErrorNote message={error} />;
  if (loading || !data || !status) return <OverviewSkeleton />;

  const c = data.counts;
  const next = nextStep(c, target);
  // Default to the engine with the most answers, so the headline rests on the biggest sample.
  const providers = [...latest.entries()].sort((a, b) => (b[1][0]?.n_responses ?? 0) - (a[1][0]?.n_responses ?? 0));
  const ep = engine ?? providers[0]?.[0] ?? "";
  const rows = latest.get(ep) ?? [];
  const me = rows.find((r) => r.brand === target);
  const leader = [...rows].sort((a, b) => (b.mention_rate ?? 0) - (a.mention_rate ?? 0))[0];
  const kpi = data.kpis.find((k) => k.provider === ep);
  const sov = data.sov.find((k) => k.provider === ep);
  const targetColor = brandColor(target);

  // One point per round on this engine, one line per brand.
  const rounds = [...new Set(data.history.filter((h) => h.provider === ep).map((h) => h.started_at))].sort();
  const trend = rounds.map((t) => {
    const row: Record<string, string | number | null> = { label: when(t) };
    for (const h of data.history) if (h.provider === ep && h.started_at === t) row[h.brand] = h.mention_rate;
    return row;
  });
  const mySeries = trend.map((t) => Number(t[target] ?? 0));
  const heat = data.categories
    .filter((x) => x.provider === ep)
    .map((x) => ({ category: x.category, brand: x.brand, value: x.mention_rate, n: x.n_responses }));

  const hasData = data.history.length > 0;

  return (
    <div className="space-y-6">
      {/* ---------- hero ---------- */}
      <section className="grid items-center gap-8 pb-2 lg:grid-cols-[minmax(0,1fr)_minmax(0,440px)] lg:gap-10">
        <div className="rise-in min-w-0">
          <p className="inline-flex items-center gap-2 rounded-full border bg-card/60 px-3 py-1 text-xs text-muted-foreground backdrop-blur">
            <span className={cn("live-dot size-1.5 rounded-full", hasData ? "bg-[var(--glint)] shadow-[0_0_8px_var(--glint)]" : "bg-muted-foreground")} />
            {rows[0] ? (
              <span className="num">
                Latest round {when(rows[0].started_at)}, {rows[0].n_responses} answers
              </span>
            ) : (
              "Waiting for the first round"
            )}
          </p>

          {me && leader ? (
            <h1 className="mt-5 font-[family-name:var(--font-sora)] text-[2.1rem] leading-[1.08] font-light tracking-[-0.035em] sm:text-[3.2rem]">
              {target} is in{" "}
              <span className="num font-semibold">
                <CountUp value={me.mention_rate ?? 0} format={asOf100} />
              </span>{" "}
              of every 100 answers on {providerLabel(ep)}.
            </h1>
          ) : (
            <h1 className="mt-5 font-[family-name:var(--font-sora)] text-[2.1rem] leading-[1.08] font-light tracking-[-0.035em] sm:text-[3.2rem]">
              See how AI talks about {target || "your brand"}.
            </h1>
          )}
          <p className="mt-4 text-[1.05rem] text-muted-foreground">
            {!hasData
              ? "Ask the AI engines a few shopping questions to take the first reading."
              : leader && leader.brand !== target
                ? `${leader.brand} leads at ${pct(leader.mention_rate)}.`
                : `${target} leads every brand on this engine.`}
          </p>

          <div className="mt-6">
            <EnginePicker providers={providers.map(([p]) => p)} ep={ep} onPick={setEngine} />
          </div>

          {hasData && (
            <div className="mt-8 grid grid-cols-2 gap-x-6 gap-y-5 border-t pt-6 sm:grid-cols-4">
              <Readout
                label="Named"
                term="mention_rate"
                value={<CountUp value={me?.mention_rate ?? 0} format={asPct} />}
                foot={
                  <span className="flex items-center gap-2">
                    <Sparkline values={mySeries} color={targetColor} />
                    <Delta value={kpi?.delta} />
                  </span>
                }
              />
              <Readout
                label="Share of voice"
                term="share_of_voice"
                value={<CountUp value={sov?.value ?? me?.share_of_voice ?? 0} format={asPct} />}
                foot={<Delta value={sov?.delta} />}
              />
              <Readout
                label="List position"
                term="list_position"
                value={me?.avg_rank != null ? `#${num(me.avg_rank)}` : "–"}
                foot={<span className="text-xs text-muted-foreground">lower is better</span>}
              />
              <Readout
                label="Gaps to fix"
                term="gap"
                value={<CountUp value={c.opportunities ?? 0} format={asInt} />}
                foot={
                  c.opportunities ? (
                    <Link href="/fix" className="text-xs text-[var(--signal)] hover:underline">
                      Review
                    </Link>
                  ) : undefined
                }
              />
            </div>
          )}
        </div>

        <div className="min-w-0">
          <SignalOrbit rows={rows} brands={brands} target={target} engine={providerLabel(ep) || "waiting"} />
        </div>
      </section>

      <Pipeline next={next} />

      <LiveStrip data={data} />

      {hasData && (
        <>
          <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
            <BrandRace rows={rows} brands={brands} target={target} />
            <section className={cn(panel, "rise-in")} style={{ animationDelay: "220ms" }}>
              <h2 className="mb-4 text-lg font-semibold">
                <Term term="mention_rate">Over time</Term>
              </h2>
              {trend.length > 1 ? (
                <TrendArea data={trend} series={brands} target={target} height={230} />
              ) : (
                <div className="grid h-[230px] place-items-center rounded-xl border border-dashed text-sm text-muted-foreground">
                  The trend line starts after a second round.
                </div>
              )}
            </section>
          </div>

          <div className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
            <section className={cn(panel, "rise-in")} style={{ animationDelay: "260ms" }}>
              <h2 className="mb-4 text-lg font-semibold">By engine</h2>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {providers.map(([p, prow]) => {
                  const mine = prow.find((r) => r.brand === target);
                  const top = [...prow].sort((a, b) => (b.mention_rate ?? 0) - (a.mention_rate ?? 0))[0];
                  const on = p === ep;
                  return (
                    <button
                      key={p}
                      type="button"
                      aria-pressed={on}
                      onClick={() => setEngine(p)}
                      className={cn(
                        "flex items-center gap-3 rounded-xl border p-3 text-left transition-all",
                        "focus-visible:outline-2 focus-visible:outline-ring",
                        on
                          ? "border-[var(--signal)] bg-[color-mix(in_oklch,var(--signal)_10%,transparent)] shadow-[0_0_24px_-8px_var(--glow)]"
                          : "hover:border-[color-mix(in_oklch,var(--signal)_50%,var(--border))]",
                      )}
                    >
                      <span className="relative grid place-items-center">
                        <Gauge value={mine?.mention_rate ?? 0} color={targetColor} />
                        <span className="num absolute text-sm font-semibold">{pct(mine?.mention_rate)}</span>
                      </span>
                      <span className="min-w-0">
                        <span className="block font-medium">{providerLabel(p)}</span>
                        {top && top.brand !== target ? (
                          <span className="mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground">
                            <span className="size-2 rounded-full" style={{ background: brandColor(top.brand, brands.indexOf(top.brand)) }} />
                            <span className="truncate">
                              {top.brand} {pct(top.mention_rate)}
                            </span>
                          </span>
                        ) : (
                          <span className="mt-0.5 block text-xs text-gain">You lead</span>
                        )}
                      </span>
                    </button>
                  );
                })}
              </div>
            </section>

            <section className={cn(panel, "rise-in")} style={{ animationDelay: "300ms" }}>
              <div className="mb-3 flex items-center justify-between gap-3">
                <h2 className="text-lg font-semibold">
                  <Term term="gap">Top gaps</Term>
                </h2>
                <Button asChild variant="ghost" size="sm">
                  <Link href="/fix">
                    All gaps <ArrowRight />
                  </Link>
                </Button>
              </div>
              {data.top_opportunities.length ? (
                <ul className="space-y-1">
                  {data.top_opportunities.map((o, i) => (
                    <li key={i}>
                      <Link
                        href="/fix"
                        className="group block rounded-lg px-2 py-2.5 transition-colors hover:bg-[color-mix(in_oklch,var(--signal)_8%,transparent)]"
                      >
                        <span className="flex items-start gap-3">
                          <span className="min-w-0 flex-1 text-sm leading-snug">{o.title}</span>
                          {o.review && <StatusPill status={o.review} />}
                        </span>
                        <span className="mt-2 flex items-center gap-3">
                          <span className="relative h-1.5 flex-1 overflow-hidden rounded-full bg-muted" title="Priority">
                            <span
                              className="grow absolute inset-y-0 left-0 rounded-full bg-[linear-gradient(90deg,var(--signal),var(--glint))]"
                              style={{ width: `${Math.min(100, o.priority_score ?? 0)}%`, animationDelay: `${300 + i * 80}ms` }}
                            />
                          </span>
                          <span className="shrink-0 text-xs text-muted-foreground">
                            {humanise(o.gap_type)}
                            {o.effort && `, ${o.effort} effort`}
                          </span>
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="rounded-xl border border-dashed px-4 py-8 text-center text-sm text-muted-foreground">
                  No gaps yet. They appear once a round is diagnosed.
                </p>
              )}
            </section>
          </div>

          {heat.length > 0 && (
            <section className={cn(panel, "rise-in")} style={{ animationDelay: "340ms" }}>
              <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-lg font-semibold">By product category</h2>
                <span className="text-xs text-muted-foreground">Stronger colour means named more often</span>
              </div>
              <Heatmap rows={heat} brands={brands} />
            </section>
          )}

          <details className="glass group">
            <summary className="flex cursor-pointer list-none items-center gap-2 px-5 py-4 font-medium sm:px-6">
              Rounds, cost and speed
              <span className="text-sm font-normal text-muted-foreground">for analysts</span>
              <ChevronDown className="ml-auto size-4 text-muted-foreground transition-transform group-open:rotate-180" />
            </summary>
            <div className="space-y-5 border-t px-5 py-5 sm:px-6">
              <div className="flex flex-wrap items-center gap-3">
                <ReportButton kind="run" runId={rows[0]?.run_id} label="Download this round as PDF" />
                <span className="text-sm text-muted-foreground">
                  <Term term="round">A printable report of the latest round</Term>
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px] text-sm">
                  <thead className="text-left text-xs text-muted-foreground">
                    <tr className="border-b">
                      <th className="py-2 font-normal">Started</th>
                      <th className="font-normal">AI engine</th>
                      <th className="font-normal">Status</th>
                      <th className="text-right font-normal">Questions</th>
                      <th className="text-right font-normal">Failed</th>
                      <th className="text-right font-normal">Cost</th>
                      <th className="text-right font-normal">Avg answer time</th>
                    </tr>
                  </thead>
                  <tbody className="num">
                    {data.ops.map((o) => (
                      <tr key={o.run_id} className="border-b last:border-0">
                        <td className="py-2.5">{when(o.started_at)}</td>
                        <td>{providerLabel(o.provider)}</td>
                        <td>
                          <StatusPill status={o.status} />
                        </td>
                        <td className="text-right">{o.calls}</td>
                        <td className={cn("text-right", o.errors && "text-loss")}>{o.errors}</td>
                        <td className="text-right text-muted-foreground">{usd(o.cost_usd)}</td>
                        <td className="text-right">{ms(o.avg_latency_ms)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Figures describe the questions, engines and dates measured, nothing wider. AI answers vary between
                rounds, so repeat rounds before drawing conclusions. <Explain term="round" />
              </p>
            </div>
          </details>
        </>
      )}
    </div>
  );
}
