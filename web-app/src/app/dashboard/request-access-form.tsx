"use client";

import { useActionState } from "react";

import { buttonClass, inputClass } from "@/components/ui";

import { type ActionState, requestAccess } from "./actions";

const initial: ActionState = { error: null };

export function RequestAccessForm() {
  const [state, action, pending] = useActionState(requestAccess, initial);
  return (
    <form action={action} className="mt-4 grid gap-3 sm:grid-cols-2">
      <label className="text-sm font-medium sm:col-span-2">
        Full name
        <input name="full_name" required maxLength={80} className={`${inputClass} mt-1`} />
      </label>
      <label className="text-sm font-medium">
        Designation
        <input
          name="designation"
          required
          maxLength={80}
          placeholder="e.g. Student counsellor"
          className={`${inputClass} mt-1`}
        />
      </label>
      <label className="text-sm font-medium">
        Department <span className="font-normal text-zinc-500">(optional)</span>
        <input name="department" maxLength={80} className={`${inputClass} mt-1`} />
      </label>
      <div className="flex items-center gap-3 sm:col-span-2">
        <button className={buttonClass} disabled={pending}>
          {pending ? "Sending…" : "Send request"}
        </button>
        {state.error && <span className="text-sm text-red-700">{state.error}</span>}
      </div>
    </form>
  );
}
