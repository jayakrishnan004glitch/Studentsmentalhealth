"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import { api, ApiError } from "@/lib/api";
import { createClient } from "@/utils/supabase/server";

export type ActionState = { error: string | null; ok?: boolean };

async function run(fn: () => Promise<unknown>): Promise<ActionState> {
  try {
    await fn();
  } catch (e) {
    if (e instanceof ApiError) return { error: e.detail };
    throw e; // includes redirect() to /login
  }
  refresh();
  return { error: null, ok: true };
}

export async function signOut() {
  const supabase = await createClient();
  await supabase.auth.signOut();
  redirect("/login");
}

export async function updateAlert(_: ActionState, form: FormData): Promise<ActionState> {
  const id = Number(form.get("id"));
  const status = String(form.get("status"));
  const note = String(form.get("note") ?? "").trim();
  return run(() =>
    api(`/alerts/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status, ...(note ? { note } : {}) }),
    }),
  );
}

export async function setUserRole(_: ActionState, form: FormData): Promise<ActionState> {
  const id = String(form.get("id"));
  const role = String(form.get("role"));
  return run(() => api(`/admin/users/${id}`, { method: "PATCH", body: JSON.stringify({ role }) }));
}

export async function createLink(_: ActionState, form: FormData): Promise<ActionState> {
  const moduleNo = String(form.get("module") ?? "");
  const source = String(form.get("source_name") ?? "").trim();
  return run(() =>
    api("/study/links", {
      method: "POST",
      body: JSON.stringify({
        subject_id: Number(form.get("subject_id")),
        module: moduleNo ? Number(moduleNo) : null,
        kind: String(form.get("kind")),
        title: String(form.get("title") ?? "").trim(),
        url: String(form.get("url") ?? "").trim(),
        source_name: source || null,
      }),
    }),
  );
}

export async function toggleLink(_: ActionState, form: FormData): Promise<ActionState> {
  const id = Number(form.get("id"));
  const active = form.get("active") === "true";
  return run(() =>
    api(`/study/links/${id}`, { method: "PATCH", body: JSON.stringify({ active }) }),
  );
}

function text(form: FormData, key: string): string {
  return String(form.get(key) ?? "").trim();
}

/** A signed-in account without staff access asks to become a coordinator. */
export async function requestAccess(_: ActionState, form: FormData): Promise<ActionState> {
  const department = text(form, "department");
  return run(() =>
    api("/staff-requests", {
      method: "POST",
      body: JSON.stringify({
        full_name: text(form, "full_name"),
        designation: text(form, "designation"),
        department: department || null,
      }),
    }),
  );
}

export async function decideStaffRequest(_: ActionState, form: FormData): Promise<ActionState> {
  const id = Number(form.get("id"));
  const decision = String(form.get("decision"));
  return run(() =>
    api(`/admin/staff-requests/${id}`, { method: "PATCH", body: JSON.stringify({ decision }) }),
  );
}

/** Forwards the upload (pasted text or a file) to the backend as multipart. */
export async function uploadKbDocument(_: ActionState, form: FormData): Promise<ActionState> {
  const body = new FormData();
  for (const key of ["title", "category", "source_url"]) {
    const v = text(form, key);
    if (v) body.set(key, v);
  }
  const file = form.get("file");
  const pasted = text(form, "text");
  if (file instanceof File && file.size > 0) body.set("file", file, file.name);
  else if (pasted) body.set("text", pasted);
  return run(() => api("/kb/documents", { method: "POST", body }));
}

export async function setKbVerified(_: ActionState, form: FormData): Promise<ActionState> {
  const id = Number(form.get("id"));
  const verified = form.get("verified") === "true";
  return run(() =>
    api(`/kb/documents/${id}`, { method: "PATCH", body: JSON.stringify({ verified }) }),
  );
}

export async function deleteKbDocument(_: ActionState, form: FormData): Promise<ActionState> {
  const id = Number(form.get("id"));
  return run(() => api(`/kb/documents/${id}`, { method: "DELETE" }));
}

/** Approve or reject a new student account. */
export async function decideSignup(_: ActionState, form: FormData): Promise<ActionState> {
  const id = String(form.get("user_id"));
  const decision = String(form.get("decision"));
  return run(() =>
    api(`/approvals/${id}`, { method: "PATCH", body: JSON.stringify({ decision }) }),
  );
}
