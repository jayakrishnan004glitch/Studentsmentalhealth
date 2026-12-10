import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { Suspense } from "react";

import { Card, Chip, NotAuthorised, Skeleton } from "@/components/ui";
import { api, ApiError, getStaff } from "@/lib/api";
import { EXAM_KIND_LABEL, formatDate, formatTime } from "@/lib/format";
import type { AttendanceSession, Course, Exam, RosterStudent } from "@/lib/types";

import { AttendanceForm, ExamFlagButton, ExamForm } from "../../forms";

export const metadata: Metadata = { title: "Course" };

export default function CoursePage({ params }: PageProps<"/dashboard/academics/courses/[id]">) {
  return (
    <div className="space-y-6">
      <Link href="/dashboard/academics" className="text-sm text-zinc-500 hover:underline">
        ← Academics
      </Link>
      <Suspense fallback={<Skeleton rows={4} />}>
        <CourseDetail params={params} />
      </Suspense>
    </div>
  );
}

async function CourseDetail({ params }: Pick<PageProps<"/dashboard/academics/courses/[id]">, "params">) {
  if (!(await getStaff())) return <NotAuthorised what="academics" />;
  await connection(); // "today" for the attendance date is request-time
  const today = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id < 1) notFound();
  let data: [Course[], RosterStudent[], AttendanceSession[], Exam[]];
  try {
    data = await Promise.all([
      api<Course[]>("/academics/courses"),
      api<RosterStudent[]>(`/academics/courses/${id}/roster`),
      api<AttendanceSession[]>(`/academics/courses/${id}/attendance`),
      api<Exam[]>(`/academics/exams?course_id=${id}`),
    ]);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
  const [courses, roster, sessions, exams] = data;
  const course = courses.find((c) => c.id === id);
  if (!course) notFound();

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">
          <span className="font-mono">{course.code}</span> · {course.name}
        </h1>
        <Chip>
          {course.department} · Year {course.year}
        </Chip>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="space-y-6 lg:col-span-3">
          <Card>
            <h2 className="font-medium">Take attendance</h2>
            <AttendanceForm courseId={course.id} roster={roster} today={today} />
          </Card>

          <Card>
            <h2 className="font-medium">Exams</h2>
            {exams.length === 0 ? (
              <p className="mt-2 text-sm text-zinc-500">No exams yet.</p>
            ) : (
              <ul className="mt-3 space-y-3">
                {exams.map((e) => (
                  <li key={e.id} className="glass-soft rounded-2xl p-3 text-sm">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{e.title}</span>
                      <Chip>{EXAM_KIND_LABEL[e.kind]}</Chip>
                      {e.published ? <Chip>Timetable published</Chip> : <Chip>Draft</Chip>}
                      {e.results_published && <Chip>Results published</Chip>}
                    </div>
                    <p className="mt-1 text-zinc-500">
                      {formatDate(e.exam_date)}
                      {e.start_time && `, ${formatTime(e.start_time)}`}
                      {e.end_time && ` to ${formatTime(e.end_time)}`}
                      {e.venue && ` · ${e.venue}`} · max {e.max_marks} · {e.marks_entered} marked
                      {e.class_average !== null && ` · average ${e.class_average}`}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-2">
                      {e.published ? (
                        <ExamFlagButton examId={e.id} field="published" value={false}>
                          Unpublish timetable
                        </ExamFlagButton>
                      ) : (
                        <ExamFlagButton examId={e.id} field="published" value primary>
                          Publish to timetable
                        </ExamFlagButton>
                      )}
                      <Link href={`/dashboard/academics/exams/${e.id}`} className="glass-soft rounded-full px-3 py-1 text-xs font-medium">
                        Enter marks
                      </Link>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <h2 className="font-medium">New exam</h2>
            <ExamForm courseId={course.id} />
          </Card>
        </div>

        <div className="space-y-6 lg:col-span-2">
          <Card className="p-0">
            <h2 className="px-5 pt-5 font-medium">Students ({roster.length})</h2>
            <ul className="mt-3 divide-y divide-white/60 dark:divide-white/10">
              {roster.map((r) => {
                const low = r.attendance_pct !== null && r.attendance_pct < 75;
                return (
                  <li key={r.student_id} className="flex items-center gap-3 px-5 py-2 text-sm">
                    <span className="min-w-0 flex-1 truncate">{r.name ?? r.email}</span>
                    <span className="text-xs text-zinc-500">
                      {r.attended}/{r.total}
                    </span>
                    <span className={`w-14 text-right font-medium ${low ? "text-red-600 dark:text-red-400" : ""}`}>
                      {r.attendance_pct === null ? "—" : `${r.attendance_pct}%`}
                    </span>
                  </li>
                );
              })}
            </ul>
            <p className="px-5 pt-2 pb-4 text-xs text-zinc-500">Below 75% is shown in red.</p>
          </Card>
          <Card>
            <h2 className="font-medium">Recent classes</h2>
            <ul className="mt-2 space-y-1 text-sm">
              {sessions.length === 0 && <li className="text-zinc-500">No attendance taken yet.</li>}
              {sessions.slice(0, 12).map((s) => (
                <li key={s.id} className="flex justify-between">
                  <span>
                    {formatDate(s.held_on)} · period {s.period}
                  </span>
                  <span className="text-zinc-500">
                    {s.present}/{s.total} present
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
