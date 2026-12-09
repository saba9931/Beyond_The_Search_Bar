"use client";

import { Check, Copy, Download, Play, Send, Trash2, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Empty, ErrorNote, JobBar, Loading, PageHeader, Panel, StatusPill } from "@/components/bits";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { useApi, useJob } from "@/hooks/use-api";
import { api, downloadFile, type Delivery, type Pulse, type Schedule, type SitePageRow, type Webhook } from "@/lib/api";
import { pct, providerLabel, when } from "@/lib/format";
import { cn } from "@/lib/utils";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

// ---------------------------------------------------------------- weekly pulse

export function PulseView() {
  const sched = useApi<{ schedule: Schedule | null; scheduler_running: boolean }>("/schedule");
  const pulses = useApi<Pulse[]>("/pulses");
  const run = useJob(() => {
    pulses.reload();
    sched.reload();
  });
  const s = sched.data?.schedule;
  const [draft, setDraft] = useState<Partial<Schedule>>({});
  const v = { cadence: "weekly", weekday: 0, hour_utc: 3, repeats: 1, enabled: true, panel_version: "v0", ...s, ...draft } as Schedule;

  const save = async () => {
    try {
      await api.put("/schedule", {
        cadence: v.cadence,
        weekday: v.weekday,
        hour_utc: v.hour_utc,
        panel_version: v.panel_version,
        providers: v.providers ?? null,
        repeats: v.repeats,
        enabled: v.enabled,
      });
      toast.success(v.enabled ? "Pulse scheduled" : "Pulse paused");
      setDraft({});
      sched.reload();
    } catch (e) {
      toast.error("Could not save", { description: (e as Error).message });
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Weekly pulse"
        lede="Ask the question panel on every engine with a key, on a fixed schedule, then measure, find gaps, write briefs and analyse each round without anyone pressing a button."
        actions={
          <Button disabled={run.busy} onClick={() => run.start("/jobs/pulse", { panel_version: v.panel_version, repeats: v.repeats }, "Pulse")}>
            <Play className="size-4" /> Run a pulse now
          </Button>
        }
      />
      <JobBar job={run.job} />
      {sched.error && <ErrorNote message={sched.error} />}
      <Panel
        title="Schedule"
        note={
          s?.next_run_at && s.enabled
            ? `Next pulse ${when(s.next_run_at)}${s.last_run_at ? ` · last ${when(s.last_run_at)} (${s.last_status ?? "running"})` : ""}`
            : "Not scheduled yet."
        }
        action={
          sched.data && (
            <span className={cn("inline-flex items-center gap-1.5 text-xs", sched.data.scheduler_running ? "text-gain" : "text-muted-foreground")}>
              <span className={cn("size-2 rounded-full", sched.data.scheduler_running ? "live-dot bg-[var(--gain)]" : "bg-muted-foreground")} />
              {sched.data.scheduler_running ? "Scheduler running" : "Scheduler off (SCHEDULER_ENABLED)"}
            </span>
          )
        }
      >
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5 lg:items-end">
          <div className="space-y-1.5">
            <Label>How often</Label>
            <Select value={v.cadence} onValueChange={(c) => setDraft({ ...draft, cadence: c as Schedule["cadence"] })}>
              <SelectTrigger aria-label="How often">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="weekly">Every week</SelectItem>
                <SelectItem value="daily">Every day</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Day</Label>
            <Select disabled={v.cadence === "daily"} value={String(v.weekday)} onValueChange={(d) => setDraft({ ...draft, weekday: Number(d) })}>
              <SelectTrigger aria-label="Day">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {DAYS.map((d, i) => (
                  <SelectItem key={d} value={String(i)}>
                    {d}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="hour">Hour (UTC)</Label>
            <Input id="hour" type="number" min={0} max={23} value={v.hour_utc} onChange={(e) => setDraft({ ...draft, hour_utc: Number(e.target.value) })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="repeats">Times each question is asked</Label>
            <Input id="repeats" type="number" min={1} max={5} value={v.repeats} onChange={(e) => setDraft({ ...draft, repeats: Number(e.target.value) })} />
          </div>
          <div className="flex items-center justify-between gap-3 lg:justify-end">
            <label className="flex items-center gap-2 text-sm">
              <Switch checked={v.enabled} onCheckedChange={(on) => setDraft({ ...draft, enabled: on })} /> On
            </label>
            <Button onClick={save}>Save</Button>
          </div>
        </div>
        <p className="mt-4 text-xs text-muted-foreground">
          Each pulse uses one API call per question, engine and repeat. Free Gemini keys allow about 20 calls a day, so keep
          the panel small or add a paid key.
        </p>
      </Panel>
      <Panel title="Past pulses">
        {pulses.error && <ErrorNote message={pulses.error} />}
        {pulses.loading && !pulses.data && <Loading rows={2} />}
        {pulses.data && !pulses.data.length && <Empty title="No pulses yet" />}
        <ul className="space-y-2">
          {pulses.data?.map((p) => (
            <li key={p.pulse_id} className="rounded-lg border px-4 py-3 text-sm">
              <div className="flex flex-wrap items-center gap-3">
                <StatusPill status={p.status} />
                <span>{when(p.created_at)}</span>
                <span className="text-muted-foreground">
                  {p.summary.rounds ?? 0} rounds · {p.summary.insights ?? 0} findings · {p.summary.gaps ?? 0} gaps
                </span>
              </div>
              {p.summary.headlines?.map((h, i) => (
                <p key={i} className="num mt-1 text-xs text-muted-foreground">
                  {providerLabel(h.provider)}: {h.target} {pct(h.target_rate)} · leader {h.leader ?? "–"} {pct(h.leader_rate)}
                </p>
              ))}
              {p.error && <p className="mt-1 text-loss">{p.error}</p>}
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}

// ---------------------------------------------------------------- brand website (onboarding)

function SkipNote({ result }: { result: unknown }) {
  const r = result as { saved?: number; skipped?: Record<string, number> } | null;
  if (!r) return null;
  const skipped = Object.entries(r.skipped ?? {});
  return (
    <p className="mt-2 text-xs text-muted-foreground">
      {r.saved ?? 0} pages saved for review.
      {skipped.length > 0 && ` Skipped: ${skipped.map(([k, n]) => `${n} ${k}`).join(", ")}.`}
      {r.skipped?.["fetch failed"] &&
        " Sites with bot protection refuse automated readers: allow the user agent BeyondTheSearchBar, or add the pages to the knowledge base instead."}
    </p>
  );
}

export function WebsiteView() {
  const pages = useApi<SitePageRow[]>("/site-pages");
  const read = useJob(() => pages.reload());
  const [url, setUrl] = useState("");
  const review = async (id: string, status: SitePageRow["status"]) => {
    try {
      await api.post(`/site-pages/${id}/review`, { status });
      pages.reload();
    } catch (e) {
      toast.error("Could not update", { description: (e as Error).message });
    }
  };
  const approved = pages.data?.filter((p) => p.status === "approved").length ?? 0;
  return (
    <div className="space-y-6">
      <PageHeader
        title="Brand website"
        lede="Read your own site (robots.txt respected) so content briefs can point at real pages to strengthen instead of starting from a blank template. Pages are used only after you approve them."
      />
      <Panel title="Read the site">
        <form
          className="flex flex-col gap-3 sm:flex-row"
          onSubmit={(e) => {
            e.preventDefault();
            read.start("/jobs/site-read", { base_url: url, max_pages: 25 }, "Website read");
          }}
        >
          <Input placeholder="https://www.yourbrand.com" value={url} onChange={(e) => setUrl(e.target.value)} aria-label="Website address" />
          <Button type="submit" disabled={read.busy || url.trim().length < 4}>
            Read up to 25 pages
          </Button>
        </form>
        <div className="mt-3">
          <JobBar job={read.job} />
        </div>
        <SkipNote result={read.job?.status === "done" ? read.job.result : null} />
      </Panel>
      <Panel title="Pages" note={pages.data ? `${approved} approved of ${pages.data.length}` : undefined}>
        {pages.error && <ErrorNote message={pages.error} />}
        {pages.data && !pages.data.length && <Empty title="No pages read yet" />}
        <ul className="space-y-2">
          {pages.data?.map((p) => (
            <li key={p.page_id} className="flex items-start gap-3 rounded-lg border px-4 py-3">
              <div className="min-w-0 flex-1">
                <a href={p.url} target="_blank" rel="noreferrer" className="block truncate font-medium hover:underline">
                  {p.title ?? p.url}
                </a>
                <p className="truncate text-xs text-muted-foreground">{p.url}</p>
                <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">{p.preview}</p>
              </div>
              <StatusPill status={p.status} />
              <Button variant="ghost" size="icon" aria-label="Approve page" onClick={() => review(p.page_id, "approved")}>
                <Check className="size-4" />
              </Button>
              <Button variant="ghost" size="icon" aria-label="Reject page" onClick={() => review(p.page_id, "rejected")}>
                <X className="size-4" />
              </Button>
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}

// ---------------------------------------------------------------- integrations (CRM, BI)

const EXPORTS = [
  ["opportunities", "Gaps", "Every gap with priority and status"],
  ["insights", "Findings", "Every finding from every analysed round"],
  ["visibility", "Visibility", "Mention rate and share of voice per round, brand and category"],
  ["pulses", "Pulses", "Every scheduled run and its outcome"],
] as const;

export function IntegrationsView() {
  const hooks = useApi<{ webhooks: Webhook[]; events: string[] }>("/webhooks");
  const log = useApi<Delivery[]>("/webhooks/deliveries");
  const [form, setForm] = useState({ name: "", url: "", events: ["insights.ready", "gap.found", "pulse.completed"] });
  const [secret, setSecret] = useState<string | null>(null);

  const create = async () => {
    try {
      const out = await api.post<{ webhook_id: string; secret: string }>("/webhooks", form);
      setSecret(out.secret);
      setForm({ ...form, name: "", url: "" });
      hooks.reload();
    } catch (e) {
      toast.error("Could not add the endpoint", { description: (e as Error).message });
    }
  };
  const act = async (fn: () => Promise<unknown>, ok: string) => {
    try {
      await fn();
      toast.success(ok);
      hooks.reload();
      log.reload();
    } catch (e) {
      toast.error("Failed", { description: (e as Error).message });
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Integrations"
        lede="Send findings into the tools your team already uses. Any CRM or automation tool that accepts a webhook (Salesforce Flow, HubSpot workflows, Zoho, Zapier, Make, Slack) can receive signed events; anything with a CSV import can take the exports."
      />
      <Panel
        title="Webhooks"
        note="Each event is a JSON POST signed with HMAC-SHA256 (header X-BTSB-Signature). Owners only. Payloads carry summaries and ids, never raw answers."
      >
        {hooks.error && <ErrorNote message={hooks.error} />}
        <div className="grid gap-3 md:grid-cols-[1fr_2fr_auto] md:items-end">
          <div className="space-y-1.5">
            <Label htmlFor="wh-name">Name</Label>
            <Input id="wh-name" placeholder="Salesforce" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="wh-url">HTTPS endpoint</Label>
            <Input id="wh-url" placeholder="https://…" value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} />
          </div>
          <Button onClick={create} disabled={!form.name || !form.url.startsWith("https://")}>
            Add
          </Button>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {hooks.data?.events.map((ev) => {
            const on = form.events.includes(ev);
            return (
              <button
                key={ev}
                type="button"
                onClick={() => setForm({ ...form, events: on ? form.events.filter((x) => x !== ev) : [...form.events, ev] })}
                className={cn("rounded-full border px-3 py-1 text-xs", on ? "border-primary bg-primary/15 text-primary" : "text-muted-foreground")}
              >
                {ev}
              </button>
            );
          })}
        </div>
        {secret && (
          <div className="mt-4 rounded-lg border border-[var(--glint)]/40 bg-[var(--glint)]/5 p-3 text-sm">
            <p className="font-medium">Signing secret: shown once, copy it into the receiving system now.</p>
            <div className="mt-2 flex items-center gap-2">
              <code className="num min-w-0 flex-1 truncate rounded bg-muted px-2 py-1 text-xs">{secret}</code>
              <Button
                size="sm"
                variant="outline"
                onClick={() => navigator.clipboard.writeText(secret).then(() => toast.success("Copied"))}
              >
                <Copy className="size-3.5" /> Copy
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setSecret(null)}>
                Done
              </Button>
            </div>
          </div>
        )}
        <ul className="mt-5 space-y-2">
          {hooks.data?.webhooks.map((w) => (
            <li key={w.webhook_id} className="flex flex-wrap items-center gap-3 rounded-lg border px-4 py-3 text-sm">
              <div className="min-w-0 flex-1">
                <p className="font-medium">{w.name}</p>
                <p className="truncate text-xs text-muted-foreground">
                  {w.url} · {w.events.join(", ")}
                </p>
              </div>
              {w.last_sent_at && (
                <span className={cn("text-xs", w.last_error ? "text-loss" : "text-gain")}>
                  {w.last_error ?? `HTTP ${w.last_status}`} · {when(w.last_sent_at)}
                </span>
              )}
              <Button size="sm" variant="outline" onClick={() => act(() => api.post(`/webhooks/${w.webhook_id}/test`), "Test sent")}>
                <Send className="size-3.5" /> Test
              </Button>
              <Button variant="ghost" size="icon" aria-label="Delete webhook" onClick={() => act(() => api.del(`/webhooks/${w.webhook_id}`), "Deleted")}>
                <Trash2 className="size-4" />
              </Button>
            </li>
          ))}
        </ul>
        {!!log.data?.length && (
          <details className="mt-4 text-sm">
            <summary className="cursor-pointer text-muted-foreground">Recent deliveries ({log.data.length})</summary>
            <ul className="mt-2 space-y-1">
              {log.data.map((d) => (
                <li key={d.delivery_id} className="num flex gap-3 text-xs">
                  <span className="w-36 shrink-0 text-muted-foreground">{when(d.created_at)}</span>
                  <span className="w-32 shrink-0">{d.event}</span>
                  <span className="truncate">{d.name}</span>
                  <span className={cn("ml-auto", d.error ? "text-loss" : "text-gain")}>{d.error ?? d.status_code}</span>
                </li>
              ))}
            </ul>
          </details>
        )}
      </Panel>
      <Panel title="Exports" note="CSV files for Salesforce Data Import, HubSpot, a BI tool or a spreadsheet.">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {EXPORTS.map(([id, label, note]) => (
            <button
              key={id}
              type="button"
              onClick={() =>
                downloadFile(`/export/${id}`, `${id}.csv`).catch((e: Error) => toast.error("Download failed", { description: e.message }))
              }
              className="glass flex items-start gap-3 p-4 text-left transition-transform hover:-translate-y-0.5"
            >
              <Download className="mt-0.5 size-4 shrink-0 text-primary" />
              <span>
                <span className="block font-medium">{label}</span>
                <span className="text-xs text-muted-foreground">{note}</span>
              </span>
            </button>
          ))}
        </div>
      </Panel>
    </div>
  );
}
