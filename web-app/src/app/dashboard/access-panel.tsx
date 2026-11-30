import { Card } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { StaffRequest } from "@/lib/types";

import { RequestAccessForm } from "./request-access-form";

/** Shown on the dashboard to signed-in accounts that are not (yet) staff. */
export async function AccessPanel() {
  const req = await api<StaffRequest | null>("/staff-requests/me");

  if (req?.status === "pending") {
    return (
      <Card className="max-w-xl">
        <div className="flex items-center gap-3">
          <span className="relative flex size-3">
            <span className="absolute inline-flex size-full animate-ping rounded-full bg-amber-400 opacity-60" />
            <span className="relative inline-flex size-3 rounded-full bg-amber-500" />
          </span>
          <h2 className="text-lg font-semibold">Waiting for admin approval</h2>
        </div>
        <p className="mt-3 text-sm text-zinc-600 dark:text-zinc-400">
          Your coordinator request was sent {formatDateTime(req.created_at)}. You will see student
          alerts here as soon as an admin approves it. Until then no student data is shown.
        </p>
        <dl className="glass-soft mt-4 grid gap-2 rounded-2xl p-4 text-sm sm:grid-cols-3">
          <Item label="Name">{req.full_name}</Item>
          <Item label="Designation">{req.designation}</Item>
          <Item label="Department">{req.department ?? "—"}</Item>
        </dl>
      </Card>
    );
  }

  return (
    <Card className="max-w-xl">
      <h2 className="text-lg font-semibold">
        {req?.status === "rejected" ? "Your request was not approved" : "Request coordinator access"}
      </h2>
      <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
        {req?.status === "rejected"
          ? "Please check with your college admin, then you can ask again."
          : "This account does not have access to student alerts. If you are a counsellor or wellbeing coordinator, ask an admin for access. If you are a student, please use the MH Companion app."}
      </p>
      <RequestAccessForm />
    </Card>
  );
}

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-zinc-500">{label}</dt>
      <dd className="mt-0.5 font-medium">{children}</dd>
    </div>
  );
}
