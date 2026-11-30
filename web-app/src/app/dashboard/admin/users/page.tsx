import type { Metadata } from "next";
import { Suspense } from "react";

import { Card, inputClass, NotAuthorised, secondaryButtonClass, Skeleton } from "@/components/ui";
import { api, getAdmin } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { AdminUser, Role } from "@/lib/types";

import { RoleForm } from "./role-form";
import { PendingStaffRequests } from "./staff-requests";

export const metadata: Metadata = { title: "Users" };

const ROLES: Role[] = ["student", "counsellor", "admin"];

export default function UsersPage({ searchParams }: PageProps<"/dashboard/admin/users">) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Users</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          Approve coordinator sign-ups and manage roles here. Every change is audited.
        </p>
      </div>
      <Suspense fallback={<Skeleton rows={4} />}>
        <Users searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function Users({ searchParams }: Pick<PageProps<"/dashboard/admin/users">, "searchParams">) {
  const admin = await getAdmin();
  if (!admin) return <NotAuthorised what="user management" />;
  const sp = await searchParams;
  const q = typeof sp.q === "string" ? sp.q : "";
  const role = typeof sp.role === "string" && ROLES.includes(sp.role as Role) ? sp.role : "";
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (role) params.set("role", role);
  const users = await api<AdminUser[]>(`/admin/users?${params}`);

  return (
    <>
      <PendingStaffRequests />
      <form className="flex flex-wrap gap-2" role="search">
        <input
          name="q"
          defaultValue={q}
          placeholder="Search email or pseudonym"
          className={`${inputClass} max-w-xs`}
        />
        <select name="role" defaultValue={role} className={`${inputClass} w-auto`}>
          <option value="">All roles</option>
          {ROLES.map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </select>
        <button className={secondaryButtonClass}>Search</button>
      </form>

      <Card className="overflow-x-auto p-0">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-white/60 text-xs text-zinc-500 dark:border-white/10">
            <tr>
              <th className="px-4 py-3 font-medium">Email</th>
              <th className="px-4 py-3 font-medium">Pseudonym</th>
              <th className="px-4 py-3 font-medium">Joined</th>
              <th className="px-4 py-3 font-medium">Role</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/60 dark:divide-white/10">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="px-4 py-3">{u.email ?? "—"}</td>
                <td className="px-4 py-3 font-mono">{u.pseudonym}</td>
                <td className="px-4 py-3 text-zinc-500">{formatDate(u.created_at)}</td>
                <td className="px-4 py-3">
                  {u.id === admin.id ? (
                    <span className="text-zinc-500">{u.role} (you)</span>
                  ) : (
                    <RoleForm id={u.id} role={u.role} />
                  )}
                </td>
              </tr>
            ))}
            {users.length === 0 && (
              <tr>
                <td colSpan={4} className="px-4 py-6 text-center text-zinc-500">
                  No users match.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
    </>
  );
}
