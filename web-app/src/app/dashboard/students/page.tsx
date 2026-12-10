import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { Card, inputClass, NotAuthorised, secondaryButtonClass, Skeleton } from "@/components/ui";
import { api, getStaff } from "@/lib/api";
import type { StudentRow } from "@/lib/types";

export const metadata: Metadata = { title: "Students" };

export default function StudentsPage({ searchParams }: PageProps<"/dashboard/students">) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Students</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          Profiles and academic records. Wellbeing data is never shown here: it stays
          pseudonymous in Alerts.
        </p>
      </div>
      <Suspense fallback={<Skeleton rows={5} />}>
        <Students searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function Students({ searchParams }: Pick<PageProps<"/dashboard/students">, "searchParams">) {
  if (!(await getStaff())) return <NotAuthorised what="student records" />;
  const sp = await searchParams;
  const get = (k: string) => (typeof sp[k] === "string" ? (sp[k] as string) : "");
  const params = new URLSearchParams();
  for (const k of ["q", "department", "year"]) if (get(k)) params.set(k, get(k));
  const students = await api<StudentRow[]>(`/students?${params}`);

  return (
    <>
      <form className="flex flex-wrap gap-2" role="search">
        <input name="q" defaultValue={get("q")} placeholder="Search name or email" className={`${inputClass} max-w-xs`} />
        <input name="department" defaultValue={get("department")} placeholder="Department" className={`${inputClass} w-36 uppercase`} />
        <select name="year" defaultValue={get("year")} aria-label="Year" className={`${inputClass} w-auto`}>
          <option value="">All years</option>
          {[1, 2, 3, 4].map((y) => (
            <option key={y} value={y}>
              Year {y}
            </option>
          ))}
        </select>
        <button className={secondaryButtonClass}>Filter</button>
      </form>
      <Card className="overflow-x-auto p-0">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-white/60 text-xs text-zinc-500 dark:border-white/10">
            <tr>
              <th className="px-4 py-3 font-medium">Name</th>
              <th className="px-4 py-3 font-medium">Class</th>
              <th className="px-4 py-3 font-medium">Attendance</th>
              <th className="px-4 py-3 font-medium">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/60 dark:divide-white/10">
            {students.map((s) => (
              <tr key={s.student_id} className="hover:bg-white/40 dark:hover:bg-white/5">
                <td className="px-4 py-3">
                  <Link href={`/dashboard/students/${s.student_id}`} className="font-medium hover:underline">
                    {s.name ?? "No name"}
                  </Link>
                  <span className="block text-xs text-zinc-500">{s.email}</span>
                </td>
                <td className="px-4 py-3">{[s.department, s.year && `Year ${s.year}`].filter(Boolean).join(" · ") || "—"}</td>
                <td className={`px-4 py-3 font-medium ${s.attendance_pct !== null && s.attendance_pct < 75 ? "text-red-600 dark:text-red-400" : ""}`}>
                  {s.attendance_pct === null ? "—" : `${s.attendance_pct}%`}
                </td>
                <td className="px-4 py-3 capitalize">{s.approval}</td>
              </tr>
            ))}
            {students.length === 0 && (
              <tr>
                <td colSpan={4} className="px-4 py-6 text-center text-zinc-500">
                  No students match.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
    </>
  );
}
