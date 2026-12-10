import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { Suspense } from "react";

import { Card, Chip, NotAuthorised, Skeleton } from "@/components/ui";
import { api, ApiError, getStaff } from "@/lib/api";
import { EXAM_KIND_LABEL, formatDate, formatTime } from "@/lib/format";
import type { DmMessage, StudentRecord } from "@/lib/types";

import { Chat } from "../../messages/chat";

export const metadata: Metadata = { title: "Student record" };

export default function StudentPage({ params }: PageProps<"/dashboard/students/[id]">) {
  return (
    <div className="space-y-6">
      <Link href="/dashboard/students" className="text-sm text-zinc-500 hover:underline">
        ← Students
      </Link>
      <Suspense fallback={<Skeleton rows={4} />}>
        <Record params={params} />
      </Suspense>
    </div>
  );
}

async function Record({ params }: Pick<PageProps<"/dashboard/students/[id]">, "params">) {
  if (!(await getStaff())) return <NotAuthorised what="student records" />;
  await connection();
  const id = (await params).id;
  let s: StudentRecord;
  let messages: DmMessage[];
  try {
    [s, messages] = await Promise.all([
      api<StudentRecord>(`/students/${id}`),
      api<DmMessage[]>(`/messages/threads/${id}`),
    ]);
  } catch (e) {
    if (e instanceof ApiError && (e.status === 404 || e.status === 422)) notFound();
    throw e;
  }
  const a = s.academics;
  const name = s.name ?? "this student";

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <div className="space-y-6 lg:col-span-3">
        <Card>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight">{s.name ?? "No name"}</h1>
            <Chip>{[s.department, s.year && `Year ${s.year}`].filter(Boolean).join(" · ") || "Class not set"}</Chip>
            <Chip>{s.approval}</Chip>
          </div>
          <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
            {s.email} · joined {formatDate(s.created_at)} · overall attendance{" "}
            <strong className={s.attendance_pct !== null && s.attendance_pct < 75 ? "text-red-600" : ""}>
              {s.attendance_pct === null ? "—" : `${s.attendance_pct}%`}
            </strong>
          </p>
          <p className="mt-2 text-xs text-zinc-500">
            Opening this record is logged. Wellbeing data is not part of student records.
          </p>
        </Card>

        <Card>
          <h2 className="font-medium">Attendance</h2>
          {a.attendance.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">No courses for this class.</p>
          ) : (
            <ul className="mt-3 space-y-3">
              {a.attendance.map((c) => {
                const low = c.attendance_pct !== null && c.attendance_pct < 75;
                return (
                  <li key={c.course_id} className="text-sm">
                    <div className="flex justify-between">
                      <span>
                        <span className="font-mono">{c.code}</span> · {c.name}
                      </span>
                      <span className={`font-medium ${low ? "text-red-600 dark:text-red-400" : ""}`}>
                        {c.attendance_pct === null ? "—" : `${c.attendance_pct}%`}{" "}
                        <span className="font-normal text-zinc-500">
                          ({c.attended}/{c.total})
                        </span>
                      </span>
                    </div>
                    <div className="mt-1 h-2 rounded-full bg-zinc-200 dark:bg-zinc-800">
                      <div
                        className={`h-2 rounded-full ${low ? "bg-red-500" : "bg-teal-600"}`}
                        style={{ width: `${c.attendance_pct ?? 0}%` }}
                      />
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        <Card>
          <h2 className="font-medium">Marks</h2>
          {a.marks.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">No marks entered yet.</p>
          ) : (
            <table className="mt-3 w-full text-left text-sm">
              <tbody className="divide-y divide-white/60 dark:divide-white/10">
                {a.marks.map((m) => (
                  <tr key={m.exam_id}>
                    <td className="py-2">
                      <span className="font-mono">{m.course_code}</span> · {m.title}
                      <span className="block text-xs text-zinc-500">
                        {EXAM_KIND_LABEL[m.kind]} · {formatDate(m.exam_date)}
                        {m.class_average !== null && ` · class average ${m.class_average}`}
                      </span>
                    </td>
                    <td className="py-2 text-right font-medium">
                      {m.absent ? <span className="text-red-600">Absent</span> : `${m.marks} / ${m.max_marks}`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="mt-2 text-xs text-zinc-500">Includes marks not yet published to the student.</p>
        </Card>

        <Card>
          <h2 className="font-medium">Upcoming exams</h2>
          {a.timetable.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">None.</p>
          ) : (
            <ul className="mt-2 space-y-1 text-sm">
              {a.timetable.map((e) => (
                <li key={e.id}>
                  {formatDate(e.exam_date)} {formatTime(e.start_time)} · <span className="font-mono">{e.course_code}</span>{" "}
                  {e.title} {!e.published && <Chip>Draft</Chip>}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <div className="lg:col-span-2">
        <Card>
          <h2 className="mb-3 font-medium">Messages with {name}</h2>
          <Chat studentId={s.student_id} studentName={name} messages={messages} />
        </Card>
      </div>
    </div>
  );
}
