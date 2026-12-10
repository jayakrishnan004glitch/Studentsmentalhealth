"use client";

import { useActionState, useEffect, useRef, useState } from "react";

import { buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import type { MarkRow, RosterStudent } from "@/lib/types";

import type { ActionState } from "../actions";
import {
  createCourse,
  createExam,
  createNotice,
  deleteNotice,
  saveAttendance,
  saveMarks,
  setExamFlag,
} from "./actions";

const initial: ActionState = { error: null };

function Status({ state, pending, okText }: { state: ActionState; pending: boolean; okText: string }) {
  if (state.error) return <span className="text-sm text-red-700 dark:text-red-400">{state.error}</span>;
  if (state.ok && !pending) return <span className="text-sm text-emerald-700 dark:text-emerald-400">{okText}</span>;
  return null;
}

/** Clears the form after a successful save. */
function useResetOnOk(state: ActionState) {
  const ref = useRef<HTMLFormElement>(null);
  useEffect(() => {
    if (state.ok) ref.current?.reset();
  }, [state]);
  return ref;
}

const label = "block text-sm font-medium";

export function CourseForm() {
  const [state, action, pending] = useActionState(createCourse, initial);
  const ref = useResetOnOk(state);
  return (
    <form ref={ref} action={action} className="mt-3 grid gap-3 sm:grid-cols-2">
      <label className={label}>
        Course code
        <input name="code" required placeholder="CST301" className={`${inputClass} mt-1 uppercase`} />
      </label>
      <label className={label}>
        Course name
        <input name="name" required maxLength={120} placeholder="Formal Languages" className={`${inputClass} mt-1`} />
      </label>
      <label className={label}>
        Department
        <input name="department" required maxLength={20} placeholder="CSE" className={`${inputClass} mt-1 uppercase`} />
      </label>
      <label className={label}>
        Year
        <select name="year" required defaultValue="" className={`${inputClass} mt-1`}>
          <option value="" disabled>
            Choose
          </option>
          {[1, 2, 3, 4].map((y) => (
            <option key={y} value={y}>
              Year {y}
            </option>
          ))}
        </select>
      </label>
      <div className="flex items-center gap-3 sm:col-span-2">
        <button className={buttonClass} disabled={pending}>
          {pending ? "Adding…" : "Add course"}
        </button>
        <Status state={state} pending={pending} okText="Course added." />
      </div>
    </form>
  );
}

export function AttendanceForm({
  courseId,
  roster,
  today,
}: {
  courseId: number;
  roster: RosterStudent[];
  today: string; // YYYY-MM-DD in IST, from the server
}) {
  const [state, action, pending] = useActionState(saveAttendance, initial);
  const [present, setPresent] = useState<Set<string>>(() => new Set(roster.map((r) => r.student_id)));
  const toggle = (id: string) =>
    setPresent((p) => {
      const n = new Set(p);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  if (roster.length === 0) {
    return (
      <p className="mt-2 text-sm text-zinc-500">
        No students in this class yet. Students join automatically when their sign-up has this
        department and year and is approved.
      </p>
    );
  }
  return (
    <form action={action} className="mt-3 space-y-3">
      <input type="hidden" name="course_id" value={courseId} />
      <div className="flex flex-wrap items-end gap-3">
        <label className={label}>
          Date
          <input type="date" name="held_on" required defaultValue={today} max={today} className={`${inputClass} mt-1 w-auto`} />
        </label>
        <label className={label}>
          Period
          <select name="period" defaultValue="1" className={`${inputClass} mt-1 w-auto`}>
            {[1, 2, 3, 4, 5, 6, 7, 8].map((p) => (
              <option key={p} value={p}>
                Period {p}
              </option>
            ))}
          </select>
        </label>
        <div className="ml-auto flex gap-2 text-xs">
          <button type="button" className="glass-soft rounded-full px-3 py-1" onClick={() => setPresent(new Set(roster.map((r) => r.student_id)))}>
            All present
          </button>
          <button type="button" className="glass-soft rounded-full px-3 py-1" onClick={() => setPresent(new Set())}>
            All absent
          </button>
        </div>
      </div>
      <ul className="grid gap-2 sm:grid-cols-2">
        {roster.map((r) => {
          const on = present.has(r.student_id);
          return (
            <li key={r.student_id}>
              <label
                className={`flex cursor-pointer items-center gap-3 rounded-2xl px-3 py-2 text-sm ring-1 transition ${
                  on
                    ? "bg-emerald-50 ring-emerald-300 dark:bg-emerald-950/40 dark:ring-emerald-800"
                    : "bg-red-50 ring-red-200 dark:bg-red-950/30 dark:ring-red-900"
                }`}
              >
                <input
                  type="checkbox"
                  name="present"
                  value={r.student_id}
                  checked={on}
                  onChange={() => toggle(r.student_id)}
                  className="size-4 accent-teal-700"
                />
                <span className="min-w-0 flex-1 truncate">{r.name ?? r.email}</span>
                <span className="text-xs font-medium">{on ? "Present" : "Absent"}</span>
              </label>
            </li>
          );
        })}
      </ul>
      <div className="flex items-center gap-3">
        <button className={buttonClass} disabled={pending}>
          {pending ? "Saving…" : `Save attendance (${present.size}/${roster.length} present)`}
        </button>
        <Status state={state} pending={pending} okText="Attendance saved." />
      </div>
    </form>
  );
}

export function ExamForm({ courseId }: { courseId: number }) {
  const [state, action, pending] = useActionState(createExam, initial);
  const ref = useResetOnOk(state);
  return (
    <form ref={ref} action={action} className="mt-3 grid gap-3 sm:grid-cols-3">
      <input type="hidden" name="course_id" value={courseId} />
      <label className={`${label} sm:col-span-2`}>
        Title
        <input name="title" required maxLength={120} placeholder="Series Test 1" className={`${inputClass} mt-1`} />
      </label>
      <label className={label}>
        Type
        <select name="kind" defaultValue="series_test" className={`${inputClass} mt-1`}>
          <option value="series_test">Series test</option>
          <option value="internal">Internal</option>
          <option value="assignment">Assignment</option>
          <option value="lab">Lab exam</option>
          <option value="end_semester">End semester</option>
          <option value="other">Other</option>
        </select>
      </label>
      <label className={label}>
        Date
        <input type="date" name="exam_date" required className={`${inputClass} mt-1`} />
      </label>
      <label className={label}>
        Starts
        <input type="time" name="start_time" className={`${inputClass} mt-1`} />
      </label>
      <label className={label}>
        Ends
        <input type="time" name="end_time" className={`${inputClass} mt-1`} />
      </label>
      <label className={label}>
        Max marks
        <input type="number" name="max_marks" required min={1} max={1000} step="0.5" defaultValue={50} className={`${inputClass} mt-1`} />
      </label>
      <label className={`${label} sm:col-span-2`}>
        Venue <span className="font-normal text-zinc-500">(optional)</span>
        <input name="venue" maxLength={80} placeholder="Room 204" className={`${inputClass} mt-1`} />
      </label>
      <div className="flex items-center gap-3 sm:col-span-3">
        <button className={buttonClass} disabled={pending}>
          {pending ? "Creating…" : "Create exam (draft)"}
        </button>
        <Status state={state} pending={pending} okText="Exam created. Publish it to show students." />
      </div>
    </form>
  );
}

export function ExamFlagButton({
  examId,
  field,
  value,
  children,
  primary = false,
}: {
  examId: number;
  field: "published" | "results_published";
  value: boolean;
  children: React.ReactNode;
  primary?: boolean;
}) {
  const [state, action, pending] = useActionState(setExamFlag, initial);
  return (
    <form action={action} className="inline-flex items-center gap-2">
      <input type="hidden" name="exam_id" value={examId} />
      <input type="hidden" name="field" value={field} />
      <input type="hidden" name="value" value={String(value)} />
      <button disabled={pending} className={`${primary ? buttonClass : secondaryButtonClass} px-3 py-1 text-xs`}>
        {children}
      </button>
      {state.error && <span className="text-xs text-red-700">{state.error}</span>}
    </form>
  );
}

export function MarksForm({ examId, maxMarks, rows }: { examId: number; maxMarks: number; rows: MarkRow[] }) {
  const [state, action, pending] = useActionState(saveMarks, initial);
  if (rows.length === 0) return <p className="mt-2 text-sm text-zinc-500">No students in this class yet.</p>;
  return (
    <form action={action} className="mt-3">
      <input type="hidden" name="exam_id" value={examId} />
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-zinc-500">
            <tr>
              <th className="py-2 pr-3 font-medium">Student</th>
              <th className="py-2 pr-3 font-medium">Marks / {maxMarks}</th>
              <th className="py-2 font-medium">Absent</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/60 dark:divide-white/10">
            {rows.map((r) => (
              <tr key={r.student_id}>
                <td className="py-2 pr-3">
                  <input type="hidden" name="student_id" value={r.student_id} />
                  <span className="font-medium">{r.name ?? "—"}</span>{" "}
                  <span className="text-xs text-zinc-500">{r.email}</span>
                </td>
                <td className="py-2 pr-3">
                  <input
                    type="number"
                    name={`marks_${r.student_id}`}
                    min={0}
                    max={maxMarks}
                    step="0.5"
                    defaultValue={r.marks ?? ""}
                    aria-label={`Marks for ${r.name ?? r.email}`}
                    className={`${inputClass} w-28`}
                  />
                </td>
                <td className="py-2">
                  <input
                    type="checkbox"
                    name={`absent_${r.student_id}`}
                    defaultChecked={r.absent}
                    aria-label={`${r.name ?? r.email} was absent`}
                    className="size-4 accent-teal-700"
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 flex items-center gap-3">
        <button className={buttonClass} disabled={pending}>
          {pending ? "Saving…" : "Save marks"}
        </button>
        <Status state={state} pending={pending} okText="Marks saved (students see them after you publish results)." />
      </div>
    </form>
  );
}

export function NoticeForm() {
  const [state, action, pending] = useActionState(createNotice, initial);
  const ref = useResetOnOk(state);
  return (
    <form ref={ref} action={action} className="mt-3 grid gap-3 sm:grid-cols-3">
      <label className={`${label} sm:col-span-2`}>
        Title
        <input name="title" required maxLength={120} placeholder="College closed on Friday" className={`${inputClass} mt-1`} />
      </label>
      <label className={label}>
        Type
        <select name="kind" defaultValue="general" className={`${inputClass} mt-1`}>
          <option value="general">General</option>
          <option value="exam">Exam</option>
          <option value="event">Event</option>
          <option value="urgent">Urgent</option>
        </select>
      </label>
      <label className={`${label} sm:col-span-3`}>
        Message
        <textarea name="body" required rows={4} maxLength={4000} className={`${inputClass} mt-1`} />
      </label>
      <label className={label}>
        Department <span className="font-normal text-zinc-500">(blank = all)</span>
        <input name="department" maxLength={20} placeholder="CSE" className={`${inputClass} mt-1 uppercase`} />
      </label>
      <label className={label}>
        Year
        <select name="year" defaultValue="" className={`${inputClass} mt-1`}>
          <option value="">All years</option>
          {[1, 2, 3, 4].map((y) => (
            <option key={y} value={y}>
              Year {y}
            </option>
          ))}
        </select>
      </label>
      <div className="flex items-end gap-3">
        <button className={`${buttonClass} w-full`} disabled={pending}>
          {pending ? "Publishing…" : "Publish notice"}
        </button>
      </div>
      <div className="sm:col-span-3">
        <Status state={state} pending={pending} okText="Published. Students see it in My academics → Notices." />
      </div>
    </form>
  );
}

export function DeleteNoticeButton({ id }: { id: number }) {
  const [state, action, pending] = useActionState(deleteNotice, initial);
  return (
    <form action={action}>
      <input type="hidden" name="id" value={id} />
      <button disabled={pending} className="rounded-full px-2 py-1 text-xs text-red-700 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40">
        Remove
      </button>
      {state.error && <span className="text-xs text-red-700">{state.error}</span>}
    </form>
  );
}
