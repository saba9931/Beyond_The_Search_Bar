"use client";

import { Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { toast } from "sonner";

import { Empty, ErrorNote, Loading, PageHeader, Panel } from "@/components/bits";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useApi } from "@/hooks/use-api";
import { api, type Change, type ChangeImpact, type TrafficSummary } from "@/lib/api";
import { humanise, num, pts } from "@/lib/format";
import { cn } from "@/lib/utils";

const int = (v: number) => Math.round(v).toLocaleString("en-IN");

function Stat({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="glass p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="num mt-1 text-2xl font-semibold">{value}</p>
      {note && <p className="mt-0.5 text-xs text-muted-foreground">{note}</p>}
    </div>
  );
}

function Traffic({ data }: { data: TrafficSummary }) {
  const share = data.sessions ? data.ai_sessions / data.sessions : 0;
  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-4">
        <Stat label="Visits from AI assistants" value={int(data.ai_sessions)} note={`${(share * 100).toFixed(1)}% of all visits`} />
        <Stat label="Conversions from AI visits" value={int(data.ai_conversions)} />
        <Stat label="Revenue from AI visits" value={data.ai_revenue ? `₹${int(data.ai_revenue)}` : "–"} />
        <Stat label="Period" value={`${data.weeks.length} wk`} note={`${data.first_day} → ${data.last_day}`} />
      </div>
      <ResponsiveContainer width="100%" height={220}>
        <BarChart data={data.weeks} margin={{ top: 8, right: 8, left: -14, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="3 6" />
          <XAxis dataKey="week" tick={{ fontSize: 12, fill: "var(--muted-foreground)" }} tickLine={false} axisLine={false} />
          <YAxis tick={{ fontSize: 12, fill: "var(--muted-foreground)" }} tickLine={false} axisLine={false} />
          <Tooltip
            contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 10, fontSize: 12 }}
            cursor={{ fill: "var(--muted)", opacity: 0.5 }}
          />
          <Bar dataKey="ai_sessions" name="AI visits" fill="var(--signal)" radius={[4, 4, 0, 0]} animationDuration={900} />
        </BarChart>
      </ResponsiveContainer>
      <div className="grid gap-5 md:grid-cols-2">
        <div>
          <h3 className="mb-2 text-sm font-semibold">By assistant</h3>
          <ul className="space-y-1 text-sm">
            {data.by_engine.map((e) => (
              <li key={e.engine} className="flex justify-between">
                <span>{humanise(e.engine)}</span>
                <span className="num text-muted-foreground">{int(e.sessions)} visits</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="mb-2 text-sm font-semibold">Landing pages</h3>
          <ul className="space-y-1 text-sm">
            {data.top_pages.map((p) => (
              <li key={p.page} className="flex justify-between gap-3">
                <span className="truncate">{p.page}</span>
                <span className="num shrink-0 text-muted-foreground">{int(p.ai_sessions)}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

function Verdict({ id }: { id: string }) {
  const { data, error, loading } = useApi<ChangeImpact>(`/changes/${id}/impact`);
  if (error) return <ErrorNote message={error} />;
  if (loading || !data) return <Loading rows={1} />;
  const a = data.answers;
  const t = data.traffic;
  return (
    <div className="mt-3 grid gap-3 md:grid-cols-2">
      <div className={cn("rounded-lg border p-3 text-sm", a.significant && ((a.effect ?? 0) > 0 ? "border-gain/40" : "border-loss/40"))}>
        <p className="text-xs text-muted-foreground">In AI answers</p>
        {a.status === "measured" ? (
          <p className="num mt-1 text-lg font-semibold">
            {pts(a.effect)} <span className="text-xs font-normal text-muted-foreground">95% CI {pts(a.ci_low)} to {pts(a.ci_high)}</span>
          </p>
        ) : null}
        <p className="mt-1 text-muted-foreground">{a.reason}</p>
      </div>
      <div className={cn("rounded-lg border p-3 text-sm", t.status === "measured" && t.ci_low != null && t.ci_low > 1 && "border-gain/40")}>
        <p className="text-xs text-muted-foreground">In visits from AI assistants</p>
        {t.status === "measured" && t.ratio != null ? (
          <p className="num mt-1 text-lg font-semibold">
            ×{num(t.ratio, 2)}{" "}
            <span className="text-xs font-normal text-muted-foreground">
              {num(t.per_day_before)} → {num(t.per_day_after)} a day
            </span>
          </p>
        ) : null}
        <p className="mt-1 text-muted-foreground">{t.reason}</p>
      </div>
    </div>
  );
}

function Changes() {
  const list = useApi<Change[]>("/changes");
  const [form, setForm] = useState({ title: "", url: "", category: "", live_on: new Date().toISOString().slice(0, 10) });
  const [open, setOpen] = useState<string | null>(null);
  const add = async () => {
    try {
      await api.post("/changes", {
        title: form.title,
        url: form.url || null,
        category: form.category.trim().toLowerCase().replaceAll(" ", "_") || null,
        live_on: form.live_on,
      });
      toast.success("Change logged");
      setForm({ ...form, title: "", url: "" });
      list.reload();
    } catch (e) {
      toast.error("Could not log the change", { description: (e as Error).message });
    }
  };
  const remove = async (id: string) => {
    try {
      await api.del(`/changes/${id}`);
      list.reload();
    } catch (e) {
      toast.error("Could not delete", { description: (e as Error).message });
    }
  };
  return (
    <Panel
      title="Did it work?"
      note="Log each page you publish or change. We compare questions in its category with all other questions, before and after it went live (difference-in-differences), and AI-referred visits per day."
    >
      <div className="grid gap-3 md:grid-cols-[2fr_2fr_1fr_1fr_auto] md:items-end">
        <div className="space-y-1.5">
          <Label htmlFor="ch-title">What changed</Label>
          <Input id="ch-title" placeholder="New sunscreen guide" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="ch-url">Page address</Label>
          <Input id="ch-url" placeholder="https://…/sunscreen" value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="ch-cat">Question category</Label>
          <Input id="ch-cat" placeholder="sunscreen" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="ch-day">Live on</Label>
          <Input id="ch-day" type="date" value={form.live_on} onChange={(e) => setForm({ ...form, live_on: e.target.value })} />
        </div>
        <Button onClick={add} disabled={form.title.trim().length < 3}>
          Log it
        </Button>
      </div>
      <div className="mt-5">
        {list.error && <ErrorNote message={list.error} />}
        {list.data && !list.data.length && <Empty title="No changes logged yet" />}
        <ul className="space-y-3">
          {list.data?.map((c) => (
            <li key={c.change_id} className="rounded-lg border p-3">
              <div className="flex items-start justify-between gap-3">
                <button type="button" className="text-left" onClick={() => setOpen(open === c.change_id ? null : c.change_id)}>
                  <span className="block font-medium">{c.title}</span>
                  <span className="text-xs text-muted-foreground">
                    live {c.live_on}
                    {c.category ? ` · ${humanise(c.category)}` : ""}
                    {c.url ? ` · ${c.url}` : ""} · {open === c.change_id ? "hide result" : "show result"}
                  </span>
                </button>
                <Button variant="ghost" size="icon" aria-label="Delete change" onClick={() => remove(c.change_id)}>
                  <Trash2 className="size-4" />
                </Button>
              </div>
              {open === c.change_id && <Verdict id={c.change_id} />}
            </li>
          ))}
        </ul>
      </div>
    </Panel>
  );
}

export default function ImpactView() {
  const summary = useApi<TrafficSummary>("/traffic/summary");
  const file = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);

  const upload = async (f: File) => {
    setBusy(true);
    try {
      const res = await api.post<{ n_rows: number; n_ai_rows: number }>("/traffic/import", { csv: await f.text(), filename: f.name });
      toast.success(`Imported ${res.n_rows} rows`, { description: `${res.n_ai_rows} from AI assistants` });
      summary.reload();
    } catch (e) {
      toast.error("Import failed", { description: (e as Error).message });
    } finally {
      setBusy(false);
      if (file.current) file.current.value = "";
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Business impact"
        lede="Connect AI visibility to real visits and sales. Import your analytics export (GA4: Traffic acquisition by session source, with date and landing page) and log the pages you change."
        actions={
          <>
            <input ref={file} type="file" accept=".csv,text/csv" className="hidden" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
            <Button disabled={busy} onClick={() => file.current?.click()}>
              <Upload className="size-4" /> Import analytics CSV
            </Button>
          </>
        }
      />
      <Panel title="Visits from AI assistants">
        {summary.error && <ErrorNote message={summary.error} />}
        {summary.loading && !summary.data && <Loading rows={2} />}
        {summary.data && !summary.data.has_data && (
          <Empty title="No analytics imported yet">
            Export a CSV with date, session source, landing page, sessions and conversions. Visits from ChatGPT, Perplexity,
            Gemini, Copilot and Claude are picked out automatically.
          </Empty>
        )}
        {summary.data?.has_data && <Traffic data={summary.data} />}
      </Panel>
      <Changes />
    </div>
  );
}
