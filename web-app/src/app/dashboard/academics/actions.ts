"use server";

import { refresh } from "next/cache";

import { api, ApiError } from "@/lib/api";

import type { ActionState } from "../actions";

async function run(fn: () => Promise<unknown>): Promise<ActionState> {
  try {
    await fn();
  } catch (e) {
    if (e instanceof ApiError) return { error: e.detail };
    throw e;
  }
  refresh();
  return { error: null, ok: true };
}

const s = (f: FormData, k: string) => String(f.get(k) ?? "").trim();
const send = (path: string, body: unknown, method = "POST") =>
  api(path, { method, body: JSON.stringify(body) });

export async function createCourse(_: ActionState, f: FormData): Promise<ActionState> {
  return run(() =>
    send("/academics/courses", {
      code: s(f, "code"),
      name: s(f, "name"),
      department: s(f, "department"),
      year: Number(s(f, "year")),
    }),
  );
}

export async function saveAttendance(_: ActionState, f: FormData): Promise<ActionState> {
  return run(() =>
    send(`/academics/courses/${s(f, "course_id")}/attendance`, {
      held_on: s(f, "held_on"),
      period: Number(s(f, "period") || 1),
      present: f.getAll("present").map(String),
    }),
  );
}

export async function createExam(_: ActionState, f: FormData): Promise<ActionState> {
  const opt = (k: string) => s(f, k) || null;
  return run(() =>
    send("/academics/exams", {
      course_id: Number(s(f, "course_id")),
      title: s(f, "title"),
      kind: s(f, "kind"),
      max_marks: Number(s(f, "max_marks")),
      exam_date: s(f, "exam_date"),
      start_time: opt("start_time"),
      end_time: opt("end_time"),
      venue: opt("venue"),
    }),
  );
}

export async function setExamFlag(_: ActionState, f: FormData): Promise<ActionState> {
  return run(() =>
    send(
      `/academics/exams/${s(f, "exam_id")}`,
      { [s(f, "field")]: s(f, "value") === "true" },
      "PATCH",
    ),
  );
}

export async function saveMarks(_: ActionState, f: FormData): Promise<ActionState> {
  const entries = f
    .getAll("student_id")
    .map(String)
    .map((id) => {
      const absent = f.get(`absent_${id}`) === "on";
      const raw = s(f, `marks_${id}`);
      return { student_id: id, absent, marks: absent || raw === "" ? null : Number(raw) };
    });
  return run(() => send(`/academics/exams/${s(f, "exam_id")}/marks`, { entries }, "PUT"));
}

export async function createNotice(_: ActionState, f: FormData): Promise<ActionState> {
  const year = s(f, "year");
  return run(() =>
    send("/academics/notices", {
      title: s(f, "title"),
      body: s(f, "body"),
      kind: s(f, "kind"),
      department: s(f, "department") || null,
      year: year ? Number(year) : null,
    }),
  );
}

export async function deleteNotice(_: ActionState, f: FormData): Promise<ActionState> {
  return run(() => api(`/academics/notices/${s(f, "id")}`, { method: "DELETE" }));
}
