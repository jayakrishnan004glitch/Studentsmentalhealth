"use server";

import { refresh } from "next/cache";

import { api, ApiError } from "@/lib/api";

import type { ActionState } from "../actions";

export async function sendMessage(_: ActionState, f: FormData): Promise<ActionState> {
  const studentId = String(f.get("student_id"));
  const body = String(f.get("body") ?? "").trim();
  if (!body) return { error: "Write a message first" };
  try {
    await api(`/messages/threads/${studentId}`, { method: "POST", body: JSON.stringify({ body }) });
  } catch (e) {
    if (e instanceof ApiError) return { error: e.detail };
    throw e;
  }
  refresh();
  return { error: null, ok: true };
}
