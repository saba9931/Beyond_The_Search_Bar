"use client";

import { useEffect, useState } from "react";

import { brandColor } from "@/lib/brands";
import { num, pct } from "@/lib/format";
import { cn } from "@/lib/utils";

export type OrbitRow = {
  brand: string;
  mention_rate: number | null;
  share_of_voice: number | null;
  avg_rank: number | null;
};

const C = 200; // centre of the 400 x 400 view box
const CORE = 44; // radius of the AI core: a brand named in every answer would touch it
const EDGE = 176; // radius for a brand never named

/** Distance from the core for a mention rate: the more often named, the closer. */
const dist = (rate: number) => CORE + 14 + (1 - Math.max(0, Math.min(1, rate))) * (EDGE - CORE - 14);

/**
 * The signal orbit: the AI engine is the core, each brand a node whose distance from the core
 * shows how often that engine names it. Node size is the brand's share of all mentions.
 * Hover or focus a node for its numbers; switching engine moves the nodes.
 */
export function SignalOrbit({
  rows,
  brands,
  target,
  engine,
}: {
  rows: OrbitRow[];
  brands: string[];
  target: string;
  engine: string;
}) {
  const [ready, setReady] = useState(false);
  const [focus, setFocus] = useState<string | null>(null);
  useEffect(() => {
    const id = requestAnimationFrame(() => setReady(true));
    return () => cancelAnimationFrame(id);
  }, []);

  const shown = brands
    .map((b, i) => ({ row: rows.find((r) => r.brand === b), brand: b, color: brandColor(b, i), i }))
    .filter((p) => p.row);
  const step = 360 / Math.max(shown.length, 1);
  const active = shown.find((p) => p.brand === (focus ?? target)) ?? shown[0];

  return (
    <figure className="relative mx-auto w-full max-w-[460px]">
      <svg
        viewBox="0 0 400 400"
        className="w-full overflow-visible"
        role="img"
        aria-label={`How often ${engine} names each brand: ${shown.map((p) => `${p.brand} ${pct(p.row?.mention_rate)}`).join(", ")}`}
      >
        <defs>
          <radialGradient id="orbit-core">
            <stop offset="0" stopColor="#ffffff" stopOpacity="0.95" />
            <stop offset="0.35" stopColor="var(--signal)" stopOpacity="0.9" />
            <stop offset="1" stopColor="var(--signal)" stopOpacity="0" />
          </radialGradient>
          <radialGradient id="orbit-floor">
            <stop offset="0" stopColor="var(--signal)" stopOpacity="0.16" />
            <stop offset="1" stopColor="var(--signal)" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="orbit-sweep" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stopColor="var(--glint)" stopOpacity="0" />
            <stop offset="1" stopColor="var(--glint)" stopOpacity="0.28" />
          </linearGradient>
          <filter id="orbit-glow" x="-100%" y="-100%" width="300%" height="300%">
            <feGaussianBlur stdDeviation="6" />
          </filter>
        </defs>

        <circle cx={C} cy={C} r={EDGE + 8} fill="url(#orbit-floor)" />

        {/* rings at 75 / 50 / 25 / 0 % named */}
        {[0.75, 0.5, 0.25, 0].map((r, i) => (
          <g key={r}>
            <circle
              cx={C}
              cy={C}
              r={dist(r)}
              fill="none"
              stroke="var(--signal)"
              strokeOpacity={0.14 + i * 0.04}
              className="ring-draw"
              style={{ animationDelay: `${i * 120}ms` }}
            />
            {r > 0 && (
              <text x={C + 5} y={C - dist(r) + 11} className="num fill-muted-foreground text-[9px]">
                {Math.round(r * 100)}%
              </text>
            )}
          </g>
        ))}
        <g className="orbit-spin">
          <circle cx={C} cy={C} r={EDGE + 14} fill="none" stroke="var(--glint)" strokeOpacity="0.35" strokeDasharray="1 9" />
        </g>
        <g className="orbit-spin-rev">
          <circle cx={C} cy={C} r={dist(0.62)} fill="none" stroke="var(--signal)" strokeOpacity="0.25" strokeDasharray="30 14 4 14" />
        </g>

        {/* the scanning sweep */}
        <g className="orbit-sweep">
          <path d={`M ${C} ${C} L ${C + EDGE} ${C} A ${EDGE} ${EDGE} 0 0 0 ${C + EDGE * Math.cos(-0.6)} ${C + EDGE * Math.sin(-0.6)} Z`} fill="url(#orbit-sweep)" />
        </g>

        {/* brands */}
        {shown.map((p, k) => {
          const rate = p.row?.mention_rate ?? 0;
          const angle = -112 + k * step;
          const d = ready ? dist(rate) : EDGE + 40;
          const size = 7 + Math.sqrt(p.row?.share_of_voice ?? 0) * 22;
          const lit = active?.brand === p.brand;
          const isTarget = p.brand === target;
          const right = Math.cos((angle * Math.PI) / 180) >= -0.2;
          return (
            <g key={p.brand} transform={`rotate(${angle} ${C} ${C})`}>
              {/* the signal travelling from the AI to the brand */}
              <line
                x1={C + CORE}
                y1={C}
                x2={C + CORE + 1}
                y2={C}
                stroke={p.color}
                strokeOpacity={lit ? 0.95 : 0.3 + rate * 0.5}
                strokeWidth={lit ? 2 : 1.4}
                vectorEffect="non-scaling-stroke"
                className="orbit-flow orbit-node"
                style={{
                  transformOrigin: `${C + CORE}px ${C}px`,
                  transform: `scaleX(${Math.max(0, d - CORE - size)})`,
                }}
              />
              <g className="orbit-node" style={{ transform: `translate(${d}px, 0px)` }}>
                <g
                  transform={`translate(${C} ${C}) rotate(${-angle})`}
                  tabIndex={0}
                  role="button"
                  aria-label={`${p.brand}: named in ${pct(rate)} of answers, ${pct(p.row?.share_of_voice)} share of voice`}
                  aria-pressed={lit}
                  onMouseEnter={() => setFocus(p.brand)}
                  onFocus={() => setFocus(p.brand)}
                  onClick={() => setFocus(p.brand)}
                  className="orbit-node-in cursor-pointer outline-none"
                  style={{ animationDelay: `${300 + k * 140}ms` }}
                >
                  <circle r={size + 8} fill={p.color} opacity={lit ? 0.55 : 0.3} filter="url(#orbit-glow)" />
                  <circle r={size} fill={p.color} stroke={lit ? "var(--foreground)" : "transparent"} strokeWidth="2" />
                  {isTarget && <circle r={size + 6} fill="none" stroke={p.color} strokeOpacity="0.6" strokeDasharray="3 4" className="orbit-spin" style={{ transformBox: "fill-box" }} />}
                  <text
                    x={right ? size + 10 : -(size + 10)}
                    y={-2}
                    textAnchor={right ? "start" : "end"}
                    className={cn("fill-foreground text-[12px]", isTarget && "font-semibold")}
                  >
                    {p.brand}
                  </text>
                  <text
                    x={right ? size + 10 : -(size + 10)}
                    y={13}
                    textAnchor={right ? "start" : "end"}
                    className="num fill-muted-foreground text-[11px]"
                  >
                    {pct(rate)} named
                  </text>
                </g>
              </g>
            </g>
          );
        })}

        {/* the AI core */}
        <circle cx={C} cy={C} r={CORE + 10} fill="url(#orbit-core)" className="core-breathe" />
        <circle cx={C} cy={C} r={CORE - 8} fill="var(--card)" stroke="var(--signal)" strokeOpacity="0.7" />
        <text x={C} y={C - 2} textAnchor="middle" className="fill-foreground font-[family-name:var(--font-sora)] text-[15px] font-semibold">
          AI
        </text>
        <text x={C} y={C + 13} textAnchor="middle" className="fill-muted-foreground text-[9.5px]">
          {engine}
        </text>
      </svg>

      {active?.row && (
        <figcaption
          aria-live="polite"
          className="glass absolute right-0 bottom-0 w-44 px-3.5 py-3 text-xs sm:-right-2"
        >
          <span className="flex items-center gap-2 font-medium text-foreground">
            <span className="size-2.5 rounded-full" style={{ background: active.color, boxShadow: `0 0 10px ${active.color}` }} />
            <span className="truncate">{active.brand}</span>
          </span>
          <dl className="num mt-2 grid grid-cols-[1fr_auto] gap-y-1 text-muted-foreground">
            <dt>Named</dt>
            <dd className="text-right text-foreground">{pct(active.row.mention_rate)}</dd>
            <dt>Share of voice</dt>
            <dd className="text-right text-foreground">{pct(active.row.share_of_voice)}</dd>
            <dt>List position</dt>
            <dd className="text-right text-foreground">{active.row.avg_rank != null ? `#${num(active.row.avg_rank)}` : "–"}</dd>
          </dl>
        </figcaption>
      )}
      <p className="mt-1 text-center text-xs text-muted-foreground sm:text-left">Closer to the core means named more often.</p>
    </figure>
  );
}
