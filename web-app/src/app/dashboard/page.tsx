import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { Card, Chip, Skeleton, StatusBadge } from "@/components/ui";
import { api, getStaff } from "@/lib/api";
import { categoryLabel, formatDateTime, SOURCE_LABEL, timeAgo } from "@/lib/format";
import type { AlertSummary } from "@/lib/types";

import { AccessPanel } from "./access-panel";
import { RealtimeRefresh } from "./realtime-refresh";
import { SignupRequests } from "./signup-requests";

export const metadata: Metadata = { title: "Alerts" };

export default function AlertsPage({ searchParams }: PageProps<"/dashboard">) {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Alerts</h1>
          <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
            Students who asked for help or whose check-ins raised a safety flag.
          </p>
        </div>
        <RealtimeRefresh />
      </div>
      <Suspense fallback={<Skeleton rows={4} />}>
        <AlertList searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function AlertList({ searchParams }: Pick<PageProps<"/dashboard">, "searchParams">) {
  const staff = await getStaff();
  // Not staff (yet): show the coordinator request status instead of any data.
  if (!staff) return <AccessPanel />;
  const view = (await searchParams).view === "resolved" ? "resolved" : "active";
  const alerts = await api<AlertSummary[]>(`/alerts?view=${view}`);
  const open = alerts.filter((a) => a.status === "open").length;

  return (
    <>
      <SignupRequests />
      <div className="flex items-center gap-2 text-sm">
        <Tab href="/dashboard" active={view === "active"}>
          Active{view === "active" && open > 0 ? ` · ${open} need action` : ""}
        </Tab>
        <Tab href="/dashboard?view=resolved" active={view === "resolved"}>
          Resolved
        </Tab>
      </div>
      {alerts.length === 0 ? (
        <Card>
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            {view === "active"
              ? "No active alerts. New ones appear here automatically."
              : "No resolved alerts yet."}
          </p>
        </Card>
      ) : (
        <ul className="space-y-3">
          {alerts.map((a) => (
            <li key={a.id}>
              <AlertRow alert={a} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function Tab({ href, active, children }: { href: string; active: boolean; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`rounded-full px-3 py-1.5 ${
        active
          ? "btn-liquid"
          : "glass-soft text-zinc-700 hover:bg-white/70 dark:text-zinc-300 dark:hover:bg-white/10"
      }`}
    >
      {children}
    </Link>
  );
}

function AlertRow({ alert: a }: { alert: AlertSummary }) {
  const urgent = a.status === "open";
  return (
    <Link
      href={`/dashboard/alerts/${a.id}`}
      className={`glass depth-hover rise-in relative block overflow-hidden rounded-3xl p-4 ${
        urgent ? "ring-2 ring-red-400/60 dark:ring-red-500/40" : ""
      }`}
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <StatusBadge status={a.status} />
        <span className="font-mono text-sm font-semibold">{a.pseudonym}</span>
        {(a.department || a.year) && (
          <span className="text-sm text-zinc-500">
            {[a.department, a.year && `Year ${a.year}`].filter(Boolean).join(" · ")}
          </span>
        )}
        <span
          className="ml-auto text-sm text-zinc-500"
          title={formatDateTime(a.status === "resolved" && a.resolved_at ? a.resolved_at : a.last_event_at)}
        >
          {a.status === "resolved" && a.resolved_at
            ? `Resolved ${timeAgo(a.resolved_at)}`
            : `Last activity ${timeAgo(a.last_event_at)}`}
        </span>
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5">
        {a.sources.map((s) => (
          <Chip key={s}>{SOURCE_LABEL[s]}</Chip>
        ))}
        {a.categories
          .filter((c) => c !== "student_request")
          .map((c) => (
            <Chip key={c}>{categoryLabel(c)}</Chip>
          ))}
        {a.event_count > 1 && <Chip>{a.event_count} events</Chip>}
        {a.status === "acknowledged" && a.acknowledged_by_name && (
          <span className="text-xs text-zinc-500">Acknowledged by {a.acknowledged_by_name}</span>
        )}
      </div>
    </Link>
  );
}
