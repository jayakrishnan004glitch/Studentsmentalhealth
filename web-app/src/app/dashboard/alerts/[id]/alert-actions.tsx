"use client";

import { useActionState } from "react";

import { buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import type { AlertStatus } from "@/lib/types";

import { type ActionState, updateAlert } from "../../actions";

const initial: ActionState = { error: null };

export function AlertActions({ id, status }: { id: number; status: AlertStatus }) {
  const [state, action, pending] = useActionState(updateAlert, initial);

  if (status === "resolved") {
    return <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">This alert is closed.</p>;
  }

  return (
    <div className="mt-3 space-y-4">
      {status === "open" && (
        <form action={action}>
          <input type="hidden" name="id" value={id} />
          <input type="hidden" name="status" value="acknowledged" />
          <button className={`${buttonClass} w-full`} disabled={pending}>
            I&apos;m on it — acknowledge
          </button>
          <p className="mt-1.5 text-xs text-zinc-500">
            Lets other counsellors know someone is following up.
          </p>
        </form>
      )}
      <form action={action} className="space-y-2">
        <input type="hidden" name="id" value={id} />
        <input type="hidden" name="status" value="resolved" />
        <label className="block text-sm font-medium" htmlFor="note">
          Resolution note <span className="font-normal text-zinc-500">(optional)</span>
        </label>
        <textarea
          id="note"
          name="note"
          rows={3}
          maxLength={1000}
          placeholder="e.g. Met the student; referred to the campus counselling centre."
          className={inputClass}
        />
        <button className={`${secondaryButtonClass} w-full`} disabled={pending}>
          Mark resolved
        </button>
      </form>
      {state.error && (
        <p role="alert" className="text-sm text-red-700 dark:text-red-400">
          {state.error}
        </p>
      )}
    </div>
  );
}
