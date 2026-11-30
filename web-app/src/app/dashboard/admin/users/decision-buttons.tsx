"use client";

import { useActionState } from "react";

import { buttonClass, secondaryButtonClass } from "@/components/ui";

import { type ActionState, decideStaffRequest } from "../../actions";

const initial: ActionState = { error: null };

export function DecisionButtons({ id }: { id: number }) {
  const [state, action, pending] = useActionState(decideStaffRequest, initial);
  return (
    <form action={action} className="flex items-center gap-2">
      <input type="hidden" name="id" value={id} />
      <button
        name="decision"
        value="approved"
        disabled={pending}
        className={`${buttonClass} px-4 py-1.5`}
      >
        Approve
      </button>
      <button
        name="decision"
        value="rejected"
        disabled={pending}
        className={`${secondaryButtonClass} px-4 py-1.5`}
      >
        Reject
      </button>
      {state.error && <span className="text-xs text-red-700">{state.error}</span>}
    </form>
  );
}
