import type { ReactNode } from "react";

import type { AlertStatus } from "@/lib/types";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section
      className={`glass rise-in rounded-3xl p-5 ${className}`}
    >
      {children}
    </section>
  );
}

const STATUS_STYLE: Record<AlertStatus, string> = {
  open: "bg-red-100 text-red-800 ring-red-200 dark:bg-red-950 dark:text-red-200 dark:ring-red-900",
  acknowledged:
    "bg-amber-100 text-amber-900 ring-amber-200 dark:bg-amber-950 dark:text-amber-200 dark:ring-amber-900",
  resolved:
    "bg-emerald-100 text-emerald-800 ring-emerald-200 dark:bg-emerald-950 dark:text-emerald-200 dark:ring-emerald-900",
};

const STATUS_LABEL: Record<AlertStatus, string> = {
  open: "Needs action",
  acknowledged: "Acknowledged",
  resolved: "Resolved",
};

export function StatusBadge({ status }: { status: AlertStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 backdrop-blur ${STATUS_STYLE[status]}`}
    >
      {STATUS_LABEL[status]}
    </span>
  );
}

export function Chip({ children }: { children: ReactNode }) {
  return (
    <span className="glass-soft inline-flex items-center rounded-full px-2.5 py-0.5 text-xs text-zinc-700 dark:text-zinc-300">
      {children}
    </span>
  );
}

export function NotAuthorised({ what = "this page" }: { what?: string }) {
  return (
    <Card className="max-w-lg">
      <h2 className="text-lg font-semibold">Not authorised</h2>
      <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
        Your account cannot open {what}. Counsellor and admin accounts are set up by an admin. If
        you are a student, please use the MH Companion app.
      </p>
    </Card>
  );
}

export function Skeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="glass-soft h-16 animate-pulse rounded-3xl" />
      ))}
    </div>
  );
}

export const inputClass =
  "glass-soft w-full rounded-xl px-3 py-2 text-sm shadow-[inset_0_1px_3px_rgb(27_58_75/0.1)] ring-1 ring-zinc-900/15 outline-none placeholder:text-zinc-500 focus:ring-2 focus:ring-teal-600/60 dark:ring-white/25 dark:placeholder:text-zinc-400";

export const buttonClass =
  "btn-liquid inline-flex items-center justify-center rounded-full px-5 py-2 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50";

export const secondaryButtonClass =
  "glass-soft inline-flex items-center justify-center rounded-full px-5 py-2 text-sm font-medium transition hover:bg-white/70 disabled:opacity-50 dark:hover:bg-white/10";
