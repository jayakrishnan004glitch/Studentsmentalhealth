import { Card } from "@/components/ui";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import type { AdminStaffRequest } from "@/lib/types";

import { DecisionButtons } from "./decision-buttons";

/** Pending coordinator sign-ups, newest last. Hidden when there are none. */
export async function PendingStaffRequests() {
  const requests = await api<AdminStaffRequest[]>("/admin/staff-requests");
  if (requests.length === 0) return null;
  return (
    <Card className="ring-2 ring-amber-400/50">
      <h2 className="font-medium">
        Coordinator requests{" "}
        <span className="ml-1 rounded-full bg-amber-500 px-2 py-0.5 text-xs font-semibold text-white">
          {requests.length}
        </span>
      </h2>
      <p className="mt-1 text-xs text-zinc-500">
        Approving gives the account counsellor access to student alerts. Check the email belongs
        to your college staff first.
      </p>
      <ul className="mt-3 divide-y divide-white/60 dark:divide-white/10">
        {requests.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3 text-sm">
            <div className="min-w-0 flex-1">
              <p className="font-medium">
                {r.full_name}{" "}
                <span className="font-normal text-zinc-500">
                  · {r.designation}
                  {r.department && ` · ${r.department}`}
                </span>
              </p>
              <p className="truncate text-zinc-500">
                {r.email ?? "no email"} · {timeAgo(r.created_at)}
              </p>
            </div>
            <DecisionButtons id={r.id} />
          </li>
        ))}
      </ul>
    </Card>
  );
}
