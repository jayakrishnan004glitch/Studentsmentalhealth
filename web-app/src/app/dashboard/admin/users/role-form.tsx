"use client";

import { useActionState } from "react";

import { inputClass } from "@/components/ui";
import type { Role } from "@/lib/types";

import { type ActionState, setUserRole } from "../../actions";

const initial: ActionState = { error: null };

/** Changing the select submits immediately. */
export function RoleForm({ id, role }: { id: string; role: Role }) {
  const [state, action, pending] = useActionState(setUserRole, initial);
  return (
    <form action={action} className="flex items-center gap-2">
      <input type="hidden" name="id" value={id} />
      <select
        name="role"
        defaultValue={role}
        disabled={pending}
        aria-label="Role"
        className={`${inputClass} w-auto py-1`}
        onChange={(e) => e.currentTarget.form?.requestSubmit()}
      >
        <option value="student">student</option>
        <option value="counsellor">counsellor</option>
        <option value="admin">admin</option>
      </select>
      {pending && <span className="text-xs text-zinc-500">Saving…</span>}
      {state.error && <span className="text-xs text-red-700">{state.error}</span>}
    </form>
  );
}
