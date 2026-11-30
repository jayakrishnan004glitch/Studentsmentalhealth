"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { buttonClass, inputClass } from "@/components/ui";
import { createClient } from "@/utils/supabase/client";

const MIN_PASSWORD = 8;

export function SignupForm() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const get = (k: string) => String(f.get(k) ?? "").trim();
    const email = get("email");
    const password = String(f.get("password") ?? "");
    if (password !== String(f.get("confirm") ?? "")) {
      setError("The two passwords do not match.");
      return;
    }
    setBusy(true);
    setError(null);
    const { data, error } = await createClient().auth.signUp({
      email,
      password,
      options: {
        emailRedirectTo: `${window.location.origin}/login`,
        // Read by the database sign-up trigger: creates a *pending* request.
        data: {
          staff_request: {
            full_name: get("full_name"),
            designation: get("designation"),
            department: get("department") || null,
          },
        },
      },
    });
    setBusy(false);
    if (error) {
      setError(error.message);
      return;
    }
    if (data.session) {
      // Email confirmation is off: go straight to the "waiting for approval" view.
      router.replace("/dashboard");
      router.refresh();
    } else {
      setSentTo(email);
    }
  }

  if (sentTo) {
    return (
      <div role="status" className="glass-soft mt-6 rounded-2xl p-4 text-sm">
        <p className="font-medium">Check your inbox</p>
        <p className="mt-1 text-zinc-600 dark:text-zinc-400">
          We sent a confirmation link to <strong>{sentTo}</strong>. Confirm your email, then sign
          in. Your request will show as waiting until an admin approves it.
        </p>
      </div>
    );
  }

  return (
    <form onSubmit={onSubmit} className="mt-6 grid gap-4 sm:grid-cols-2">
      <label className="block text-sm font-medium sm:col-span-2">
        Full name
        <input name="full_name" required maxLength={80} autoComplete="name" className={`${inputClass} mt-1`} />
      </label>
      <label className="block text-sm font-medium">
        Designation
        <input
          name="designation"
          required
          maxLength={80}
          placeholder="e.g. Student counsellor"
          className={`${inputClass} mt-1`}
        />
      </label>
      <label className="block text-sm font-medium">
        Department <span className="font-normal text-zinc-500">(optional)</span>
        <input name="department" maxLength={80} placeholder="e.g. CSE" className={`${inputClass} mt-1`} />
      </label>
      <label className="block text-sm font-medium sm:col-span-2">
        College email
        <input name="email" type="email" required autoComplete="email" className={`${inputClass} mt-1`} />
      </label>
      <label className="block text-sm font-medium">
        Password
        <input
          name="password"
          type="password"
          required
          minLength={MIN_PASSWORD}
          autoComplete="new-password"
          className={`${inputClass} mt-1`}
        />
      </label>
      <label className="block text-sm font-medium">
        Confirm password
        <input
          name="confirm"
          type="password"
          required
          minLength={MIN_PASSWORD}
          autoComplete="new-password"
          className={`${inputClass} mt-1`}
        />
      </label>
      {error && (
        <p role="alert" className="text-sm text-red-700 sm:col-span-2 dark:text-red-400">
          {error}
        </p>
      )}
      <button type="submit" disabled={busy} className={`${buttonClass} w-full sm:col-span-2`}>
        {busy ? "Sending request…" : "Request coordinator access"}
      </button>
    </form>
  );
}
