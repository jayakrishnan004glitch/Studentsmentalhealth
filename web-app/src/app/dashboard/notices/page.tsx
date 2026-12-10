import type { Metadata } from "next";
import { connection } from "next/server";
import { Suspense } from "react";

import { Card, Chip, NotAuthorised, Skeleton } from "@/components/ui";
import { api, getStaff } from "@/lib/api";
import { audienceLabel, formatDateTime, NOTICE_KIND_LABEL } from "@/lib/format";
import type { Notice } from "@/lib/types";

import { DeleteNoticeButton, NoticeForm } from "../academics/forms";

export const metadata: Metadata = { title: "Notices" };

const KIND_STYLE: Record<string, string> = {
  urgent: "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200",
  exam: "bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-200",
  event: "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
  general: "bg-teal-100 text-teal-900 dark:bg-teal-950 dark:text-teal-200",
};

export default function NoticesPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Notices</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          Announcements for students. Publishing an exam timetable or results posts one here
          automatically.
        </p>
      </div>
      <Suspense fallback={<Skeleton rows={4} />}>
        <Notices />
      </Suspense>
    </div>
  );
}

async function Notices() {
  if (!(await getStaff())) return <NotAuthorised what="notices" />;
  await connection();
  const notices = await api<Notice[]>("/academics/notices");
  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <div className="lg:col-span-2">
        <Card>
          <h2 className="font-medium">New notice</h2>
          <NoticeForm />
        </Card>
      </div>
      <div className="space-y-3 lg:col-span-3">
        {notices.length === 0 && (
          <Card>
            <p className="text-sm text-zinc-500">No notices yet.</p>
          </Card>
        )}
        {notices.map((n) => (
          <Card key={n.id}>
            <div className="flex flex-wrap items-center gap-2">
              <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${KIND_STYLE[n.kind]}`}>
                {NOTICE_KIND_LABEL[n.kind]}
              </span>
              <h3 className="font-medium">{n.title}</h3>
              <span className="ml-auto">
                <DeleteNoticeButton id={n.id} />
              </span>
            </div>
            <p className="mt-2 text-sm whitespace-pre-line">{n.body}</p>
            <p className="mt-2 flex flex-wrap gap-2 text-xs text-zinc-500">
              <Chip>{audienceLabel(n.department, n.year)}</Chip>
              {formatDateTime(n.created_at)}
            </p>
          </Card>
        ))}
      </div>
    </div>
  );
}
