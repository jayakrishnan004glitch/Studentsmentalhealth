import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";

import { Card, NotAuthorised, Skeleton } from "@/components/ui";
import { api, getStaff } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import type { DmMessage, DmThread } from "@/lib/types";

import { Chat, InboxLive } from "./chat";

export const metadata: Metadata = { title: "Messages" };

export default function MessagesPage({ searchParams }: PageProps<"/dashboard/messages">) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Messages</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          Conversations with students. Start one from a student&apos;s record.
        </p>
      </div>
      <Suspense fallback={<Skeleton rows={4} />}>
        <Inbox searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function Inbox({ searchParams }: Pick<PageProps<"/dashboard/messages">, "searchParams">) {
  if (!(await getStaff())) return <NotAuthorised what="messages" />;
  await connection();
  const sp = await searchParams;
  const threads = await api<DmThread[]>("/messages/threads");
  const selectedId = typeof sp.s === "string" ? sp.s : threads[0]?.student_id;
  const selected = threads.find((t) => t.student_id === selectedId);
  const messages = selected ? await api<DmMessage[]>(`/messages/threads/${selected.student_id}`) : [];

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <InboxLive />
      <Card className="p-0 lg:col-span-1">
        {threads.length === 0 ? (
          <p className="p-5 text-sm text-zinc-500">No conversations yet.</p>
        ) : (
          <ul className="divide-y divide-white/60 dark:divide-white/10">
            {threads.map((t) => (
              <li key={t.student_id}>
                <Link
                  href={`/dashboard/messages?s=${t.student_id}`}
                  className={`block px-4 py-3 text-sm ${
                    t.student_id === selected?.student_id ? "bg-teal-500/10" : "hover:bg-white/40 dark:hover:bg-white/5"
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <span className="min-w-0 flex-1 truncate font-medium">{t.name ?? t.email}</span>
                    {t.unread > 0 && (
                      <span className="rounded-full bg-teal-700 px-2 py-0.5 text-xs font-semibold text-white">
                        {t.unread}
                      </span>
                    )}
                    <span className="text-xs text-zinc-500">{timeAgo(t.last_message_at)}</span>
                  </div>
                  <p className="truncate text-xs text-zinc-500">
                    {[t.department, t.year && `Year ${t.year}`].filter(Boolean).join(" · ")}
                    {t.last_message && ` · ${t.last_from_staff ? "You: " : ""}${t.last_message}`}
                  </p>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <Card className="lg:col-span-2">
        {selected ? (
          <>
            <div className="mb-3 flex items-center gap-2">
              <h2 className="font-medium">{selected.name ?? selected.email}</h2>
              <Link href={`/dashboard/students/${selected.student_id}`} className="ml-auto text-xs text-teal-700 hover:underline dark:text-teal-400">
                Open record →
              </Link>
            </div>
            <Chat
              studentId={selected.student_id}
              studentName={selected.name ?? "the student"}
              messages={messages}
              poll={false /* InboxLive already refreshes this page */}
            />
          </>
        ) : (
          <p className="text-sm text-zinc-500">Pick a conversation.</p>
        )}
      </Card>
    </div>
  );
}
