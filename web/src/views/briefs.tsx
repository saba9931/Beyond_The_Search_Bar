"use client";

import { ExternalLink, FilePlus2, FileSearch } from "lucide-react";
import { useState } from "react";

import { Empty, ErrorNote, Loading, PageHeader } from "@/components/bits";
import { useApi } from "@/hooks/use-api";
import type { BriefRow } from "@/lib/api";
import { humanise, num, when } from "@/lib/format";
import { cn } from "@/lib/utils";

function BriefCard({ row }: { row: BriefRow }) {
  const [open, setOpen] = useState(false);
  const b = row.brief;
  const strengthen = b.action === "strengthen";
  return (
    <li className="glass p-5">
      <button type="button" className="flex w-full items-start gap-4 text-left" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span
          className={cn(
            "grid size-10 shrink-0 place-items-center rounded-lg",
            strengthen ? "bg-[var(--gain)]/15 text-gain" : "bg-primary/15 text-primary",
          )}
        >
          {strengthen ? <FileSearch className="size-5" /> : <FilePlus2 className="size-5" />}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block font-semibold leading-snug">{b.headline}</span>
          <span className="mt-1 block text-sm leading-relaxed text-muted-foreground">{b.summary}</span>
          <span className="mt-2 flex flex-wrap gap-2 text-xs text-muted-foreground">
            <span className="rounded-full border px-2 py-0.5">{humanise(row.gap_type)}</span>
            {row.category && <span className="rounded-full border px-2 py-0.5">{humanise(row.category)}</span>}
            {row.priority_score != null && <span className="num rounded-full border px-2 py-0.5">priority {num(row.priority_score)}</span>}
            <span>{when(row.created_at)}</span>
          </span>
        </span>
      </button>
      {open && (
        <div className="mt-5 grid gap-6 border-t pt-5 md:grid-cols-2">
          <section>
            <h3 className="mb-2 text-sm font-semibold">Questions to answer</h3>
            <ul className="space-y-1.5 text-sm">
              {b.questions.map((q) => (
                <li key={q.prompt_id} className="flex justify-between gap-3">
                  <span>“{q.text}”</span>
                  <span className="num shrink-0 text-xs text-muted-foreground">
                    named {q.target_named}/{q.answers}
                  </span>
                </li>
              ))}
            </ul>
            <h3 className="mb-2 mt-5 text-sm font-semibold">The page must cover</h3>
            <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
              {b.must_cover.map((m) => (
                <li key={m}>{m}</li>
              ))}
            </ul>
          </section>
          <section>
            {b.page && (
              <>
                <h3 className="mb-2 text-sm font-semibold">Your page to strengthen</h3>
                <a href={b.page.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline">
                  {b.page.title ?? b.page.url} <ExternalLink className="size-3.5" />
                </a>
                <p className="num mt-1 text-xs text-muted-foreground">
                  covers {Math.round(b.page.score * 100)}% of the topic words · {b.page.status}
                </p>
              </>
            )}
            <h3 className={cn("mb-2 text-sm font-semibold", b.page && "mt-5")}>Sources the AI trusts instead</h3>
            {b.sources_ai_trusts.length ? (
              <ul className="space-y-1.5 text-sm">
                {b.sources_ai_trusts.map((s) => (
                  <li key={s.url} className="flex justify-between gap-3">
                    <a href={s.url} target="_blank" rel="noreferrer" className="truncate hover:underline">
                      {s.domain}
                      {s.owner_brand ? <span className="text-muted-foreground"> · {s.owner_brand}</span> : null}
                    </a>
                    <span className="num shrink-0 text-xs text-muted-foreground">{s.citations}×</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">No citations stored for these answers.</p>
            )}
            {!!b.pages_ai_already_cites.length && (
              <>
                <h3 className="mb-2 mt-5 text-sm font-semibold">Your pages the AI already cites</h3>
                <ul className="space-y-1 text-sm">
                  {b.pages_ai_already_cites.map((s) => (
                    <li key={s.url} className="truncate">
                      {s.url}
                    </li>
                  ))}
                </ul>
              </>
            )}
            {!!b.notes.length && (
              <ul className="mt-5 space-y-1 rounded-lg border border-dashed p-3 text-xs text-muted-foreground">
                {b.notes.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </li>
  );
}

export default function BriefsView() {
  const { data, error, loading } = useApi<BriefRow[]>("/briefs");
  return (
    <div className="space-y-5">
      <PageHeader
        title="Content briefs"
        lede="One brief per gap, built from the round's own answers and citations: the exact questions, the sites the AI cites instead of you, and whether to strengthen an existing page of yours or create one."
      />
      {error && <ErrorNote message={error} />}
      {loading && !data && <Loading rows={3} />}
      {data && !data.length && (
        <Empty title="No briefs yet">Briefs are written automatically for every gap found after a round is analysed.</Empty>
      )}
      {data && !!data.length && (
        <ul className="space-y-3">
          {data.map((r) => (
            <BriefCard key={r.brief_id} row={r} />
          ))}
        </ul>
      )}
    </div>
  );
}
