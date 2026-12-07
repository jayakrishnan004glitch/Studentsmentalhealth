"use client";

import { useActionState, useEffect, useRef, useState } from "react";

import { buttonClass, inputClass } from "@/components/ui";

import {
  type ActionState,
  deleteKbDocument,
  setKbVerified,
  uploadKbDocument,
} from "../actions";

const initial: ActionState = { error: null };

const CATEGORIES = [
  ["rules", "Rules & conduct"],
  ["academics", "Academics (attendance, KTU regulations)"],
  ["exams", "Exams"],
  ["library", "Library"],
  ["hostel", "Hostel & mess"],
  ["facilities", "Facilities (transport, canteen, labs)"],
  ["scholarships", "Scholarships & fees"],
  ["wellbeing", "Wellbeing & counselling"],
  ["other", "Other"],
] as const;

export function UploadForm() {
  const [state, action, pending] = useActionState(uploadKbDocument, initial);
  const [mode, setMode] = useState<"file" | "text">("file");
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    if (state.ok) form.current?.reset();
  }, [state]);

  const tab = (m: "file" | "text", label: string) => (
    <button
      type="button"
      onClick={() => setMode(m)}
      aria-pressed={mode === m}
      className={`rounded-full px-3 py-1 text-xs font-medium ${
        mode === m ? "btn-liquid" : "glass-soft text-zinc-700 dark:text-zinc-300"
      }`}
    >
      {label}
    </button>
  );

  return (
    <form ref={form} action={action} className="mt-4 space-y-3">
      <label className="block text-sm font-medium">
        Title
        <input
          name="title"
          required
          maxLength={200}
          placeholder="e.g. Library rules 2026"
          className={`${inputClass} mt-1`}
        />
      </label>
      <label className="block text-sm font-medium">
        Category
        <select name="category" className={`${inputClass} mt-1`} defaultValue="rules">
          {CATEGORIES.map(([v, label]) => (
            <option key={v} value={v}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label className="block text-sm font-medium">
        Official link <span className="font-normal text-zinc-500">(optional, https)</span>
        <input name="source_url" type="url" pattern="https://.*" placeholder="https://" className={`${inputClass} mt-1`} />
      </label>
      <div className="flex gap-2">
        {tab("file", "Upload file")}
        {tab("text", "Paste text")}
      </div>
      {mode === "file" ? (
        <input
          key="file"
          name="file"
          type="file"
          required
          accept=".pdf,.txt,.md,application/pdf,text/plain,text/markdown"
          className="block w-full text-sm file:mr-3 file:rounded-full file:border-0 file:bg-teal-700 file:px-4 file:py-2 file:text-sm file:font-medium file:text-white"
        />
      ) : (
        <textarea
          key="text"
          name="text"
          required
          rows={10}
          placeholder="Paste the rules here. Keep headings and numbered points; they help the chatbot cite the right rule."
          className={inputClass}
        />
      )}
      <div className="flex flex-wrap items-center gap-3">
        <button className={buttonClass} disabled={pending}>
          {pending ? "Reading and indexing…" : "Add document"}
        </button>
        {state.error && <span className="text-sm text-red-700">{state.error}</span>}
        {state.ok && !pending && (
          <span className="text-sm text-emerald-700">Added. Check it, then mark it verified.</span>
        )}
      </div>
    </form>
  );
}

export function VerifyButton({ id, verified }: { id: number; verified: boolean }) {
  const [state, action, pending] = useActionState(setKbVerified, initial);
  return (
    <form action={action} className="flex items-center gap-2">
      <input type="hidden" name="id" value={id} />
      <input type="hidden" name="verified" value={String(!verified)} />
      <button
        disabled={pending}
        className={
          verified
            ? "glass-soft rounded-full px-3 py-1 text-xs text-zinc-700 dark:text-zinc-300"
            : `${buttonClass} px-3 py-1 text-xs`
        }
      >
        {verified ? "Stop using" : "Verify"}
      </button>
      {state.error && <span className="text-xs text-red-700">{state.error}</span>}
    </form>
  );
}

export function DeleteDocButton({ id, title }: { id: number; title: string }) {
  const [state, action, pending] = useActionState(deleteKbDocument, initial);
  return (
    <form
      action={action}
      onSubmit={(e) => {
        if (!confirm(`Delete "${title}" from the knowledge base?`)) e.preventDefault();
      }}
    >
      <input type="hidden" name="id" value={id} />
      <button
        disabled={pending}
        aria-label={`Delete ${title}`}
        className="rounded-full px-2 py-1 text-xs text-red-700 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40"
      >
        Delete
      </button>
      {state.error && <span className="text-xs text-red-700">{state.error}</span>}
    </form>
  );
}
