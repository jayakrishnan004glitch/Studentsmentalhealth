import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";

import { Card, Chip, NotAuthorised, Skeleton } from "@/components/ui";
import { api, getStaff } from "@/lib/api";
import { EXAM_KIND_LABEL, formatDate, formatTime, NOTICE_KIND_LABEL, timeAgo } from "@/lib/format";
import type { AcademicsOverview, Course } from "@/lib/types";

import { CourseForm } from "./forms";

export const metadata: Metadata = { title: "Academics" };

export default function AcademicsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Academics</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          Attendance, exams, marks and notices for each class (department + year).
        </p>
      </div>
      <Suspense fallback={<Skeleton rows={4} />}>
        <Dashboard />
      </Suspense>
    </div>
  );
}

function Tile({ label, value, hint, warn = false }: { label: string; value: string; hint?: string; warn?: boolean }) {
  return (
    <Card className="depth-hover">
      <p className="text-xs font-medium tracking-wide text-zinc-500 uppercase">{label}</p>
      <p className={`mt-2 text-3xl font-semibold tracking-tight ${warn ? "text-red-600 dark:text-red-400" : ""}`}>
        {value}
      </p>
      {hint && <p className="mt-1 text-xs text-zinc-500">{hint}</p>}
    </Card>
  );
}

async function Dashboard() {
  if (!(await getStaff())) return <NotAuthorised what="academics" />;
  await connection(); // "2 min ago" and upcoming dates depend on the current time
  const [o, courses] = await Promise.all([
    api<AcademicsOverview>("/academics/overview"),
    api<Course[]>("/academics/courses"),
  ]);
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Tile label="Students" value={String(o.students)} hint="approved accounts" />
        <Tile label="Courses" value={String(o.courses)} />
        <Tile
          label="Attendance"
          value={o.attendance_pct === null ? "—" : `${o.attendance_pct}%`}
          hint="all recorded classes"
        />
        <Tile
          label="Below 75%"
          value={String(o.below_75)}
          hint="students at risk of shortage"
          warn={o.below_75 > 0}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="space-y-6 lg:col-span-3">
          <Card className="p-0">
            <h2 className="px-5 pt-5 font-medium">Courses</h2>
            {courses.length === 0 ? (
              <p className="px-5 pt-2 pb-5 text-sm text-zinc-500">No courses yet. Add one on the right.</p>
            ) : (
              <ul className="mt-3 divide-y divide-white/60 dark:divide-white/10">
                {courses.map((c) => (
                  <li key={c.id}>
                    <Link href={`/dashboard/academics/courses/${c.id}`} className="flex flex-wrap items-center gap-3 px-5 py-3 text-sm hover:bg-white/40 dark:hover:bg-white/5">
                      <span className="font-mono font-semibold">{c.code}</span>
                      <span className="min-w-0 flex-1 truncate">{c.name}</span>
                      <Chip>
                        {c.department} · Year {c.year}
                      </Chip>
                      <span className="text-zinc-500">{c.students} students</span>
                      <span
                        className={`w-16 text-right font-medium ${
                          c.attendance_pct !== null && c.attendance_pct < 75 ? "text-red-600 dark:text-red-400" : ""
                        }`}
                      >
                        {c.attendance_pct === null ? "—" : `${c.attendance_pct}%`}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <h2 className="font-medium">Upcoming exams</h2>
            {o.upcoming_exams.length === 0 ? (
              <p className="mt-2 text-sm text-zinc-500">No exams scheduled.</p>
            ) : (
              <ul className="mt-3 space-y-2">
                {o.upcoming_exams.map((e) => (
                  <li key={e.id} className="glass-soft flex flex-wrap items-center gap-x-3 gap-y-1 rounded-2xl px-3 py-2 text-sm">
                    <span className="w-24 font-medium">{formatDate(e.exam_date)}</span>
                    <span className="min-w-0 flex-1">
                      <span className="font-mono">{e.course_code}</span> · {e.title}{" "}
                      <span className="text-zinc-500">({EXAM_KIND_LABEL[e.kind]})</span>
                    </span>
                    <span className="text-zinc-500">
                      {formatTime(e.start_time)}
                      {e.venue && ` · ${e.venue}`}
                    </span>
                    {!e.published && <Chip>Draft</Chip>}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        <div className="space-y-6 lg:col-span-2">
          <Card>
            <h2 className="font-medium">Add a course</h2>
            <p className="mt-1 text-xs text-zinc-500">
              Students whose profile department and year match are added automatically.
            </p>
            <CourseForm />
          </Card>
          <Card>
            <div className="flex items-center justify-between">
              <h2 className="font-medium">Recent notices</h2>
              <Link href="/dashboard/notices" className="text-xs text-teal-700 hover:underline dark:text-teal-400">
                All notices →
              </Link>
            </div>
            <ul className="mt-3 space-y-2 text-sm">
              {o.recent_notices.length === 0 && <li className="text-zinc-500">None yet.</li>}
              {o.recent_notices.map((n) => (
                <li key={n.id}>
                  <p className="font-medium">{n.title}</p>
                  <p className="text-xs text-zinc-500">
                    {NOTICE_KIND_LABEL[n.kind]} · {timeAgo(n.created_at)}
                  </p>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
