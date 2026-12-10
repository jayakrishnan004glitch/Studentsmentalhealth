"use client";

import { useRouter } from "next/navigation";
import { useActionState, useEffect, useRef } from "react";

import { buttonClass, inputClass } from "@/components/ui";
import type { DmMessage } from "@/lib/types";
import { createClient } from "@/utils/supabase/client";

import type { ActionState } from "../actions";
import { sendMessage } from "./actions";

const initial: ActionState = { error: null };

/** Live updates: Supabase Realtime when it delivers, plus a refresh every
 * 8 seconds while the tab is visible as a guaranteed fallback. */
function useLiveRefresh(channelName: string, filter?: string, poll = true) {
  const router = useRouter();
  useEffect(() => {
    const supabase = createClient();
    const channel = supabase
      .channel(channelName)
      .on(
        "postgres_changes",
        { event: "INSERT", schema: "public", table: "dm_messages", ...(filter ? { filter } : {}) },
        () => router.refresh(),
      )
      .subscribe();
    const timer = poll
      ? setInterval(() => {
          if (document.visibilityState === "visible") router.refresh();
        }, 8000)
      : undefined;
    return () => {
      clearInterval(timer);
      supabase.removeChannel(channel);
    };
  }, [channelName, filter, poll, router]);
}

function time(iso: string) {
  return new Date(iso).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}

/** Conversation with one student: bubbles, live updates, reply box. */
export function Chat({
  studentId,
  studentName,
  messages,
  poll = true,
}: {
  studentId: string;
  studentName: string;
  messages: DmMessage[];
  poll?: boolean;
}) {
  useLiveRefresh(`dm-${studentId}`, `student_id=eq.${studentId}`, poll);
  const [state, action, pending] = useActionState(sendMessage, initial);
  const form = useRef<HTMLFormElement>(null);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (state.ok) form.current?.reset();
  }, [state]);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages.length]);

  return (
    <div className="flex h-[32rem] flex-col">
      <div className="flex-1 space-y-2 overflow-y-auto pr-1">
        {messages.length === 0 && (
          <p className="pt-10 text-center text-sm text-zinc-500">
            No messages yet. Say hello to {studentName}.
          </p>
        )}
        {messages.map((m) => (
          <div key={m.id} className={`flex ${m.from_staff ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-[80%] rounded-3xl px-4 py-2 text-sm shadow-sm ${
                m.from_staff
                  ? "rounded-br-md bg-gradient-to-br from-teal-600 to-teal-800 text-white"
                  : `glass-soft rounded-bl-md ${m.flagged ? "ring-2 ring-red-400" : ""}`
              }`}
            >
              <p className="whitespace-pre-wrap">{m.body}</p>
              <p className={`mt-1 text-[11px] ${m.from_staff ? "text-teal-100" : "text-zinc-500"}`}>
                {m.from_staff ? (m.sender_name ?? "Coordinator") : studentName} · {time(m.created_at)}
                {m.flagged && " · safety alert raised"}
              </p>
            </div>
          </div>
        ))}
        <div ref={end} />
      </div>
      <form ref={form} action={action} className="mt-3 flex items-end gap-2">
        <input type="hidden" name="student_id" value={studentId} />
        <textarea
          name="body"
          rows={2}
          maxLength={2000}
          required
          placeholder={`Message ${studentName}…`}
          className={`${inputClass} resize-none`}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              e.currentTarget.form?.requestSubmit();
            }
          }}
        />
        <button className={buttonClass} disabled={pending}>
          {pending ? "Sending…" : "Send"}
        </button>
      </form>
      {state.error && <p className="mt-1 text-sm text-red-700">{state.error}</p>}
    </div>
  );
}

/** Refreshes the inbox list when any new message arrives. */
export function InboxLive() {
  useLiveRefresh("dm-inbox");
  return null;
}
