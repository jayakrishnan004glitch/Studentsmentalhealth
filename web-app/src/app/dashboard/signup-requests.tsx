import { Card } from "@/components/ui";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import type { SignupRequest } from "@/lib/types";

import { SignupDecision } from "./signup-decision";

/** New student accounts waiting for approval. Hidden when there are none. */
export async function SignupRequests() {
  const requests = await api<SignupRequest[]>("/approvals");
  if (requests.length === 0) return null;
  return (
    <Card className="ring-2 ring-teal-500/50">
      <h2 className="font-medium">
        New student sign-ups{" "}
        <span className="ml-1 rounded-full bg-teal-700 px-2 py-0.5 text-xs font-semibold text-white">
          {requests.length}
        </span>
      </h2>
      <p className="mt-1 text-xs text-zinc-500">
        Approve students of this college so they can use the app. Their app shows “request
        pending” until you decide.
      </p>
      <ul className="mt-3 divide-y divide-white/60 dark:divide-white/10">
        {requests.map((r) => (
          <li key={r.user_id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3 text-sm">
            <div className="min-w-0 flex-1">
              <p className="font-medium">
                {r.display_name ?? "No name"}{" "}
                <span className="font-normal text-zinc-500">
                  {[r.department, r.year && `Year ${r.year}`].filter(Boolean).join(" · ")}
                </span>
              </p>
              <p className="truncate text-zinc-500">
                {r.email ?? "no email"} · signed up {timeAgo(r.created_at)}
              </p>
            </div>
            <SignupDecision userId={r.user_id} />
          </li>
        ))}
      </ul>
    </Card>
  );
}
