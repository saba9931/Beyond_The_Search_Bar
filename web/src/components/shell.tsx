"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  Brain,
  ChevronsUpDown,
  Compass,
  LayoutDashboard,
  Loader2,
  LogOut,
  Menu,
  MessagesSquare,
  Plus,
  Settings,
  ShieldCheck,
  Users,
  Workflow,
  Wrench,
} from "lucide-react";
import { useEffect, useState } from "react";

import { useAuth } from "@/components/auth";
import { ThemeToggle } from "@/components/theme-toggle";
import { startTour, Tour } from "@/components/tour";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { useApi } from "@/hooks/use-api";
import type { Status } from "@/lib/api";
import { providerLabel } from "@/lib/format";
import { cn } from "@/lib/utils";

// Four steps, in the order a person actually uses them.
export const STEPS = [
  { href: "/ask", tour: "nav-ask", icon: MessagesSquare, label: "Ask AI", note: "Send questions to the AI engines" },
  { href: "/results", tour: "nav-results", icon: BarChart3, label: "See results", note: "How often each brand is named" },
  { href: "/fix", tour: "nav-fix", icon: Wrench, label: "Fix gaps", note: "Find problems and draft fixes" },
  { href: "/check", tour: "nav-check", icon: ShieldCheck, label: "Check it worked", note: "Re-test and check accuracy" },
] as const;

const PAGE_TITLE: [string, string][] = [
  ["/ask", "Ask AI"],
  ["/results", "See results"],
  ["/fix", "Fix gaps"],
  ["/check", "Check it worked"],
  ["/models", "What drives visibility"],
  ["/insights", "AI insights"],
  ["/automation", "Automation"],
  ["/settings", "Settings"],
  ["/team", "Team"],
  ["/workspaces/new", "New workspace"],
];

export const ROLE_TEXT = { owner: "Owner", editor: "Editor", viewer: "Viewer" } as const;
export const ROLE_NOTE = {
  viewer: "can look at everything, but not run, spend or approve.",
  editor: "can also ask the AI engines, draft content and approve fixes.",
  owner: "can also invite people and change their roles.",
} as const;

const navItem = (active: boolean) =>
  cn(
    "group relative flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors",
    "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
    active
      ? "bg-[linear-gradient(90deg,color-mix(in_oklch,var(--signal)_22%,transparent),transparent)] font-medium text-foreground"
      : "text-muted-foreground hover:bg-accent/60 hover:text-foreground",
  );

/** A lit bar in the signal colour marks the current page. */
function ActiveMark({ on }: { on: boolean }) {
  return (
    <span
      aria-hidden
      className={cn(
        "absolute top-1.5 bottom-1.5 -left-3 w-[3px] rounded-r-full bg-[var(--signal)] shadow-[0_0_12px_var(--signal)] transition-opacity",
        on ? "opacity-100" : "opacity-0",
      )}
    />
  );
}

/** The product mark: an AI core with one brand in orbit, the same picture as the Overview hero. */
export function OrbitMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={className}>
      <defs>
        <radialGradient id="mark-core">
          <stop offset="0" stopColor="#fff" />
          <stop offset="0.5" stopColor="var(--signal)" />
          <stop offset="1" stopColor="var(--signal)" stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle cx="16" cy="16" r="13" fill="none" stroke="var(--signal)" strokeOpacity="0.35" />
      <circle cx="16" cy="16" r="8" fill="none" stroke="var(--glint)" strokeOpacity="0.5" strokeDasharray="2 3" />
      <circle cx="16" cy="16" r="6" fill="url(#mark-core)" />
      <g className="orbit-spin" style={{ animationDuration: "9s" }}>
        <circle cx="29" cy="16" r="2.4" fill="var(--glint)" />
      </g>
    </svg>
  );
}

function Nav({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname();
  const { required } = useAuth();
  const { data: status } = useApi<Status>("/status");
  const engines = status?.providers ?? [];
  const live = engines.filter((p) => p.has_key);

  return (
    <nav className="flex h-full flex-col gap-7" aria-label="Main">
      <Link href="/" onClick={onNavigate} className="flex items-center gap-2.5 px-3 pt-1">
        <OrbitMark className="size-8 shrink-0" />
        <span className="leading-tight">
          <span className="block whitespace-nowrap font-[family-name:var(--font-sora)] text-[0.95rem] font-semibold tracking-tight">
            Beyond the Search Bar
          </span>
          <span className="block text-[0.7rem] text-muted-foreground">AI visibility lab</span>
        </span>
      </Link>

      <WorkspaceBlock onNavigate={onNavigate} />

      <div className="space-y-1">
        <Link href="/" onClick={onNavigate} className={navItem(path === "/")} data-tour="nav-home">
          <ActiveMark on={path === "/"} />
          <LayoutDashboard className="size-4 shrink-0" />
          Overview
        </Link>
        <Link href="/insights" onClick={onNavigate} className={navItem(path.startsWith("/insights"))} data-tour="nav-insights">
          <ActiveMark on={path.startsWith("/insights")} />
          <Brain className="size-4 shrink-0" />
          AI insights
        </Link>
      </div>

      <div>
        <p className="px-3 pb-2 text-xs text-muted-foreground">The loop</p>
        <ol className="space-y-1">
          {STEPS.map((s, i) => {
            const active = path.startsWith(s.href);
            return (
              <li key={s.href}>
                <Link href={s.href} onClick={onNavigate} className={navItem(active)} data-tour={s.tour} title={s.note}>
                  <ActiveMark on={active} />
                  <span
                    className={cn(
                      "num grid size-5 shrink-0 place-items-center rounded-full border text-[0.68rem]",
                      active ? "border-[var(--signal)] bg-[var(--signal)] text-[#070b16] shadow-[0_0_10px_var(--signal)]" : "border-border",
                    )}
                  >
                    {i + 1}
                  </span>
                  {s.label}
                </Link>
              </li>
            );
          })}
        </ol>
      </div>

      <div>
        <p className="px-3 pb-2 text-xs text-muted-foreground">Workspace</p>
        <div className="space-y-1">
          <Link href="/settings" onClick={onNavigate} className={navItem(path.startsWith("/settings"))} data-tour="nav-settings">
            <ActiveMark on={path.startsWith("/settings")} />
            <Settings className="size-4 shrink-0" />
            Brands and settings
          </Link>
          <Link href="/automation" onClick={onNavigate} className={navItem(path.startsWith("/automation"))} data-tour="nav-automation">
            <ActiveMark on={path.startsWith("/automation")} />
            <Workflow className="size-4 shrink-0" />
            Automation
          </Link>
          {required && (
            <Link href="/team" onClick={onNavigate} className={navItem(path.startsWith("/team"))} data-tour="nav-team">
              <ActiveMark on={path.startsWith("/team")} />
              <Users className="size-4 shrink-0" />
              Team
            </Link>
          )}
        </div>
      </div>

      <div className="mt-auto flex flex-col gap-3 pb-1">
        {status && (
          <details className="group rounded-md px-3 text-xs">
            <summary className="flex cursor-pointer list-none items-center gap-2 py-1 text-muted-foreground hover:text-foreground">
              <span className={cn("live-dot size-1.5 rounded-full", status.db.ok ? "bg-gain shadow-[0_0_8px_var(--gain)]" : "bg-loss")} />
              {status.db.ok ? "Connected" : "Database offline"}
              <span className="ml-auto num">
                {live.length}/{engines.length} engines
              </span>
            </summary>
            <ul className="mt-2 space-y-1.5 pb-1">
              {engines.map((p) => (
                <li key={p.name} className="flex items-center gap-2">
                  <Dot ok={p.has_key} />
                  <span>{providerLabel(p.name)}</span>
                  <span className="ml-auto text-muted-foreground">{p.has_key ? "ready" : "no key"}</span>
                </li>
              ))}
            </ul>
          </details>
        )}
        <div data-tour="help-legend" className="px-3 text-xs leading-relaxed text-muted-foreground">
          <span className="mr-1 inline-grid size-4 place-items-center rounded-full border text-[0.6rem]">?</span>
          Hover it for a plain explanation.
        </div>
        <div className="flex items-center gap-2 px-1">
          <Button
            variant="ghost"
            size="sm"
            className="text-muted-foreground"
            onClick={() => {
              onNavigate?.();
              startTour();
            }}
            data-tour="tour-button"
            hint="A one-minute walkthrough of the app. You can stop it at any time."
          >
            <Compass /> Tour
          </Button>
          <div className="ml-auto">
            <ThemeToggle />
          </div>
        </div>
        <Account />
      </div>
    </nav>
  );
}

function WorkspaceBlock({ onNavigate }: { onNavigate?: () => void }) {
  const { me, workspace, setWorkspace, required } = useAuth();
  if (!workspace) return null;
  const many = (me?.workspaces.length ?? 0) > 1;
  return (
    <div className="rounded-md border bg-card px-3 py-2.5">
      <div className="relative flex items-center gap-2">
        <span className="min-w-0 flex-1">
          <span className="block text-[0.7rem] text-muted-foreground">Workspace</span>
          {many ? (
            <select
              aria-label="Switch workspace"
              className="w-full cursor-pointer appearance-none truncate bg-transparent pr-5 text-sm font-medium focus-visible:outline-none"
              value={workspace.workspace_id}
              onChange={(e) => setWorkspace(e.target.value)}
            >
              {me!.workspaces.map((w) => (
                <option key={w.workspace_id} value={w.workspace_id} className="bg-popover text-popover-foreground">
                  {w.name}
                </option>
              ))}
            </select>
          ) : (
            <span className="block truncate text-sm font-medium">{workspace.name}</span>
          )}
        </span>
        {many && <ChevronsUpDown aria-hidden className="pointer-events-none absolute right-0 bottom-0.5 size-3.5 text-muted-foreground" />}
      </div>
      {required && (
        <p className="mt-1.5 text-[0.7rem] leading-snug text-muted-foreground">
          <span className="text-foreground">{ROLE_TEXT[workspace.role]}</span>: {ROLE_NOTE[workspace.role]}
        </p>
      )}
      <Link
        href="/workspaces/new"
        onClick={onNavigate}
        className="mt-2 inline-flex items-center gap-1 text-[0.72rem] text-muted-foreground hover:text-foreground"
      >
        <Plus className="size-3" /> New workspace
      </Link>
    </div>
  );
}

function Account() {
  const { me, signOut, required } = useAuth();
  if (!me || !required) return null;
  return (
    <div className="flex items-center gap-2 border-t px-2 pt-3 text-xs">
      <span className="min-w-0 flex-1 truncate text-muted-foreground" title={me.user.email}>
        {me.user.email}
      </span>
      <Button variant="ghost" size="sm" onClick={() => void signOut()} hint="Sign out of this browser.">
        <LogOut /> Sign out
      </Button>
    </div>
  );
}

function Dot({ ok }: { ok: boolean }) {
  return <span aria-hidden className={cn("size-1.5 rounded-full", ok ? "bg-gain" : "bg-muted-foreground/40")} />;
}

// Pages shown without the app frame. /welcome is public; /sign-in shows only with sign-in on.
const BARE = new Set(["/sign-in"]);
const PUBLIC = new Set(["/welcome"]);

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const auth = useAuth();
  const bare = BARE.has(path);
  const out = auth.status === "signed-out" || auth.status === "not-configured";

  useEffect(() => {
    if (PUBLIC.has(path)) return;
    if (bare && !auth.required) router.replace("/");
    else if (!bare && out) router.replace(`/sign-in?next=${encodeURIComponent(path)}`);
  }, [bare, out, path, router, auth.required]);

  if (PUBLIC.has(path)) return <>{children}</>;
  if (bare && auth.required) return <>{children}</>;
  if (auth.status !== "signed-in") return <Centered><Loader2 className="size-5 animate-spin text-muted-foreground" /></Centered>;
  if (auth.meError)
    return (
      <Centered>
        <p className="font-medium">We could not load your account.</p>
        <p className="mt-1 text-sm text-muted-foreground">{auth.meError}</p>
        <div className="mt-4 flex justify-center gap-2">
          <Button onClick={auth.reloadMe}>Try again</Button>
          <Button variant="outline" onClick={() => void auth.signOut()}>Sign out</Button>
        </div>
      </Centered>
    );
  if (!auth.workspace && path === "/workspaces/new") return <Frame>{children}</Frame>;
  if (!auth.workspace)
    return (
      <Centered>
        <p className="font-[family-name:var(--font-sora)] text-xl font-semibold">You are signed in, but not in a workspace yet</p>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
          Ask a workspace owner to invite <span className="font-medium text-foreground">{auth.me?.user.email}</span> from
          the Team page. {auth.me?.user.email_verified ? "" : "Confirm your email first: invitations only open for confirmed addresses. "}
          Or start your own workspace.
        </p>
        <div className="mt-5 flex justify-center gap-2">
          <Button onClick={() => router.push("/workspaces/new")}>Create a workspace</Button>
          <Button variant="outline" onClick={auth.reloadMe}>Check again</Button>
          <Button variant="outline" onClick={() => void auth.signOut()}>Sign out</Button>
        </div>
      </Centered>
    );
  return <Frame key={auth.workspace!.workspace_id}>{children}</Frame>;
}

function Centered({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-dvh place-items-center px-4">
      <div className="max-w-md text-center">{children}</div>
    </div>
  );
}

/** The bar above every page: where you are, and the one action that starts the loop. */
function TopBar({ onMenu }: { onMenu?: React.ReactNode }) {
  const path = usePathname();
  const { workspace } = useAuth();
  const { data: status } = useApi<Status>("/status");
  const title = path === "/" ? "Overview" : (PAGE_TITLE.find(([p]) => path.startsWith(p))?.[1] ?? "");
  const engines = status?.providers ?? [];
  const live = engines.filter((p) => p.has_key);
  return (
    <header className="sticky top-0 z-20 border-b bg-background/70 backdrop-blur-xl">
      <div className="mx-auto flex h-14 w-full max-w-[1240px] items-center gap-3 px-4 sm:px-8">
        {onMenu}
        <p className="min-w-0 truncate text-sm">
          <span className="text-muted-foreground">{workspace?.name}</span>
          {title && (
            <>
              <span className="mx-2 text-muted-foreground/60">/</span>
              <span className="font-medium">{title}</span>
            </>
          )}
        </p>
        <div className="ml-auto flex items-center gap-3">
          {engines.length > 0 && (
            <span
              className="hidden items-center gap-2 rounded-full border px-2.5 py-1 text-xs text-muted-foreground sm:inline-flex"
              title={engines.map((p) => `${providerLabel(p.name)}: ${p.has_key ? "ready" : "no key"}`).join("\n")}
            >
              <span className={cn("live-dot size-1.5 rounded-full", live.length ? "bg-gain shadow-[0_0_8px_var(--gain)]" : "bg-loss")} />
              <span className="num">{live.length}/{engines.length}</span> engines live
            </span>
          )}
          {!path.startsWith("/ask") && (
            <Button asChild size="sm" className="btn-signal border-0" hint="Send shopping questions to the AI engines.">
              <Link href="/ask">
                <MessagesSquare /> Ask AI
              </Link>
            </Button>
          )}
        </div>
      </div>
    </header>
  );
}

function Frame({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const menu = (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button variant="ghost" size="icon" className="-ml-2 lg:hidden" aria-label="Open menu">
          <Menu />
        </Button>
      </SheetTrigger>
      <SheetContent side="left" className="rail w-72 overflow-y-auto border-r-0 px-3 py-6">
        <SheetTitle className="sr-only">Menu</SheetTitle>
        <Nav onNavigate={() => setOpen(false)} />
      </SheetContent>
    </Sheet>
  );
  return (
    <div className="relative flex min-h-dvh">
      <div aria-hidden className="signal-field" />
      <aside className="rail sticky top-0 z-10 hidden h-dvh w-64 shrink-0 overflow-y-auto border-r border-[var(--sidebar-border)] px-3 py-6 lg:block">
        <Nav />
      </aside>
      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        <TopBar onMenu={menu} />
        <main className="mx-auto w-full max-w-[1240px] flex-1 px-4 py-8 sm:px-8 lg:py-10">{children}</main>
      </div>
      <Tour />
    </div>
  );
}
