import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import { createClient } from "@/utils/supabase/server";

import type { Me } from "./types";

const API_BASE_URL = process.env.API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(detail);
  }
}

/**
 * Calls the FastAPI backend as the signed-in user. All student data goes
 * through the backend (role checks + audit log); the web app never reads
 * those tables directly.
 */
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const supabase = await createClient();
  // getClaims() verifies the JWT; getSession() then hands us the raw token.
  const { data: claims } = await supabase.auth.getClaims();
  if (!claims?.claims) redirect("/login");
  const {
    data: { session },
  } = await supabase.auth.getSession();
  if (!session) redirect("/login");

  const res = await fetch(`${API_BASE_URL}/api/v1${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      Authorization: `Bearer ${session.access_token}`,
      // FormData sets its own multipart boundary header.
      ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...init.headers,
    },
  });
  if (res.status === 401) redirect("/login");
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      // keep statusText
    }
    throw new ApiError(res.status, detail);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export type Staff = Me["profile"] & { email: string | null };

/**
 * The signed-in counsellor/admin, or null for students. Redirects if signed
 * out. cache(): the nav and the page share one lookup per request.
 */
export const getStaff = cache(async (): Promise<Staff | null> => {
  const supabase = await createClient();
  const { data } = await supabase.auth.getClaims();
  if (!data?.claims) redirect("/login");
  const me = await api<Me>("/me");
  if (me.profile.role === "student") return null;
  return { ...me.profile, email: (data.claims.email as string | undefined) ?? null };
});

/** Like getStaff() but for admin-only pages. */
export async function getAdmin(): Promise<Staff | null> {
  const staff = await getStaff();
  return staff?.role === "admin" ? staff : null;
}
