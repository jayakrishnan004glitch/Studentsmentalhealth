import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Card, Chip, NotAuthorised, Skeleton, StatusBadge } from "@/components/ui";
import { api, ApiError, getStaff } from "@/lib/api";
import { categoryLabel, formatDate, formatDateTime, SOURCE_LABEL } from "@/lib/format";
import type { AlertDetail } from "@/lib/types";

import { RealtimeRefresh } from "../../realtime-refresh";
import { AlertActions } from "./alert-actions";
import { MoodChart } from "./mood-chart";

export const metadata: Metadata = { title: "Alert" };

export default function AlertPage({ params }: PageProps<"/dashboard/alerts/[id]">) {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link href="/dashboard" className="text-sm text-zinc-500 hover:underline">
          ← All alerts
        </Link>
        <RealtimeRefresh />
      </div>
      <Suspense fallback={<Skeleton rows={3} />}>
        <Detail params={params} />
      </Suspense>
    </div>
  );
}

async function Detail({ params }: Pick<PageProps<"/dashboard/alerts/[id]">, "params">) {
  const staff = await getStaff();
  if (!staff) return <NotAuthorised what="student alerts" />;
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id < 1) notFound();

  let a: AlertDetail;
  try {
    a = await api<AlertDetail>(`/alerts/${id}`);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="space-y-6 lg:col-span-2">
        <Card>
          <div className="flex flex-wrap items-center gap-3">
            <StatusBadge status={a.status} />
            <h1 className="font-mono text-xl font-semibold">{a.pseudonym}</h1>
            <span className="text-sm text-zinc-500">
              {[a.department, a.year && `Year ${a.year}`].filter(Boolean).join(" · ") ||
                "Department not set"}
            </span>
          </div>
          <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-3">
            <Field label="Raised">{formatDateTime(a.created_at)}</Field>
            <Field label="Last activity">{formatDateTime(a.last_event_at)}</Field>
            <Field label="Events">{a.event_count}</Field>
          </dl>
          <div className="mt-4 flex flex-wrap gap-1.5">
            {a.sources.map((s) => (
              <Chip key={s}>{SOURCE_LABEL[s]}</Chip>
            ))}
            {a.categories.map((c) => (
              <Chip key={c}>{categoryLabel(c)}</Chip>
            ))}
          </div>
        </Card>

        <Card>
          <h2 className="font-medium">Mood and sleep, last 14 days</h2>
          <p className="mt-1 text-xs text-zinc-500">
            Daily averages only. Journal text is never shown to counsellors.
          </p>
          <MoodChart days={a.mood_days} />
        </Card>

        <Card>
          <h2 className="font-medium">Latest screenings</h2>
          {a.screenings.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">No questionnaires taken yet.</p>
          ) : (
            <ul className="mt-3 divide-y divide-white/60 dark:divide-white/10">
              {a.screenings.map((s) => (
                <li key={s.instrument} className="flex flex-wrap items-center gap-3 py-3 text-sm">
                  <span className="w-16 font-medium">{s.short_name}</span>
                  <LevelBar level={s.level} max={s.max_level} />
                  <span>{s.severity_label}</span>
                  {s.item9_flag && (
                    <span className="rounded bg-red-100 px-1.5 py-0.5 text-xs font-medium text-red-800 dark:bg-red-950 dark:text-red-200">
                      Item 9 flagged
                    </span>
                  )}
                  <span className="ml-auto text-zinc-500">{formatDate(s.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-3 text-xs text-zinc-500">Screening results, not a diagnosis.</p>
        </Card>
      </div>

      <div className="space-y-6">
        <Card>
          <h2 className="font-medium">Action</h2>
          <AlertActions id={a.id} status={a.status} />
          {a.acknowledged_at && (
            <p className="mt-4 text-xs text-zinc-500">
              Acknowledged {formatDateTime(a.acknowledged_at)}
              {a.acknowledged_by_name && ` by ${a.acknowledged_by_name}`}
            </p>
          )}
          {a.resolved_at && (
            <div className="mt-2 text-xs text-zinc-500">
              <p>
                Resolved {formatDateTime(a.resolved_at)}
                {a.resolved_by_name && ` by ${a.resolved_by_name}`}
              </p>
              {a.resolution_note && (
                <p className="mt-2 whitespace-pre-wrap glass-soft rounded-2xl p-3 text-sm text-zinc-800 dark:text-zinc-200">
                  {a.resolution_note}
                </p>
              )}
            </div>
          )}
        </Card>

        <Card>
          <h2 className="font-medium">Contact</h2>
          {a.contact ? (
            <dl className="mt-3 space-y-2 text-sm">
              <Field label="Name">{a.contact.display_name ?? "Not set"}</Field>
              <Field label="Email">
                {a.contact.email ? (
                  <a className="text-teal-700 underline dark:text-teal-400" href={`mailto:${a.contact.email}`}>
                    {a.contact.email}
                  </a>
                ) : (
                  "Not available"
                )}
              </Field>
            </dl>
          ) : (
            <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
              The student has not allowed counsellors to see their contact details. Follow your
              college&apos;s procedure to reach them.
            </p>
          )}
        </Card>

        <Card>
          <h2 className="font-medium">Timeline</h2>
          <ol className="mt-3 space-y-3 border-l-2 border-teal-500/30 pl-4 text-sm">
            {a.events.map((e, i) => (
              <li key={i}>
                <p className="font-medium">{SOURCE_LABEL[e.source]}</p>
                <p className="text-zinc-500">
                  {e.categories.map(categoryLabel).join(", ")} · {formatDateTime(e.created_at)}
                </p>
              </li>
            ))}
          </ol>
        </Card>
      </div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-zinc-500">{label}</dt>
      <dd className="mt-0.5">{children}</dd>
    </div>
  );
}

function LevelBar({ level, max }: { level: number; max: number }) {
  const colour = level >= max - 1 ? "bg-red-500" : level >= max / 2 ? "bg-amber-500" : "bg-teal-600";
  return (
    <span
      className="flex gap-0.5"
      role="img"
      aria-label={`Level ${level} of ${max}`}
    >
      {Array.from({ length: max + 1 }, (_, i) => (
        <span
          key={i}
          className={`h-2 w-4 rounded-sm ${i <= level ? colour : "bg-zinc-200 dark:bg-zinc-700"}`}
        />
      ))}
    </span>
  );
}
