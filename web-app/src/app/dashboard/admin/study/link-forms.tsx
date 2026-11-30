"use client";

import { useActionState, useEffect, useRef } from "react";

import { buttonClass, inputClass } from "@/components/ui";

import { type ActionState, createLink, toggleLink } from "../../actions";

const initial: ActionState = { error: null };

const KINDS = [
  ["notes", "Notes"],
  ["question_paper", "Question paper"],
  ["syllabus", "Syllabus"],
  ["video", "Video"],
  ["textbook", "Textbook"],
  ["other", "Other"],
] as const;

export function AddLinkForm({ subjectId }: { subjectId: number }) {
  const [state, action, pending] = useActionState(createLink, initial);
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    if (state.ok) form.current?.reset();
  }, [state]);

  return (
    <form ref={form} action={action} className="mt-3 grid gap-3 sm:grid-cols-2">
      <input type="hidden" name="subject_id" value={subjectId} />
      <label className="text-sm font-medium sm:col-span-2">
        Title
        <input name="title" required maxLength={200} className={`${inputClass} mt-1`} />
      </label>
      <label className="text-sm font-medium sm:col-span-2">
        URL
        <input
          name="url"
          type="url"
          required
          pattern="https://.*"
          placeholder="https://"
          className={`${inputClass} mt-1`}
        />
      </label>
      <label className="text-sm font-medium">
        Type
        <select name="kind" className={`${inputClass} mt-1`}>
          {KINDS.map(([v, label]) => (
            <option key={v} value={v}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label className="text-sm font-medium">
        Module
        <select name="module" className={`${inputClass} mt-1`}>
          <option value="">Whole subject</option>
          {[1, 2, 3, 4, 5, 6].map((m) => (
            <option key={m} value={m}>
              Module {m}
            </option>
          ))}
        </select>
      </label>
      <label className="text-sm font-medium sm:col-span-2">
        Source <span className="font-normal text-zinc-500">(optional, e.g. KTU, NPTEL)</span>
        <input name="source_name" maxLength={80} className={`${inputClass} mt-1`} />
      </label>
      <div className="flex items-center gap-3 sm:col-span-2">
        <button className={buttonClass} disabled={pending}>
          {pending ? "Adding…" : "Add link"}
        </button>
        {state.error && <span className="text-sm text-red-700">{state.error}</span>}
        {state.ok && !pending && <span className="text-sm text-emerald-700">Added.</span>}
      </div>
    </form>
  );
}

export function ToggleLinkButton({ id, active }: { id: number; active: boolean }) {
  const [state, action, pending] = useActionState(toggleLink, initial);
  return (
    <form action={action} className="flex items-center gap-2">
      <input type="hidden" name="id" value={id} />
      <input type="hidden" name="active" value={String(!active)} />
      <button
        disabled={pending}
        className="glass-soft rounded-full px-3 py-1 text-xs text-zinc-700 transition hover:bg-white/70 dark:text-zinc-300 dark:hover:bg-white/10"
      >
        {active ? "Hide" : "Show"}
      </button>
      {state.error && <span className="text-xs text-red-700">{state.error}</span>}
    </form>
  );
}
