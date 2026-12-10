import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { getStaff } from "@/lib/api";

import { signOut } from "./actions";

export const metadata: Metadata = { title: "Dashboard" };

/** Static chrome; the user-specific nav streams in behind a boundary. */
export default function DashboardLayout({ children }: LayoutProps<"/dashboard">) {
  return (
    <div className="flex flex-1 flex-col">
      <header className="glass-strong sticky top-0 z-20">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <Link href="/dashboard" className="font-semibold tracking-tight">
            MH Companion
          </Link>
          <Suspense fallback={<div className="h-5 flex-1" />}>
            <Nav />
          </Suspense>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">{children}</main>
    </div>
  );
}

async function Nav() {
  const staff = await getStaff();
  const link = "text-sm text-zinc-600 hover:text-zinc-950 dark:text-zinc-400 dark:hover:text-white";
  return (
    <>
      <nav className="flex flex-1 gap-5">
        {staff && (
          <>
            <Link href="/dashboard" className={link}>
              Alerts
            </Link>
            <Link href="/dashboard/students" className={link}>
              Students
            </Link>
            <Link href="/dashboard/messages" className={link}>
              Messages
            </Link>
            <Link href="/dashboard/academics" className={link}>
              Academics
            </Link>
            <Link href="/dashboard/notices" className={link}>
              Notices
            </Link>
            <Link href="/dashboard/kb" className={link}>
              Knowledge base
            </Link>
          </>
        )}
        {staff?.role === "admin" && (
          <>
            <Link href="/dashboard/admin/users" className={link}>
              Users
            </Link>
            <Link href="/dashboard/admin/study" className={link}>
              Study links
            </Link>
          </>
        )}
      </nav>
      <div className="flex items-center gap-3 text-sm">
        <span className="text-zinc-500">
          {staff?.email ?? "Signed in"}
          {staff && (
            <span className="ml-2 rounded bg-teal-100 px-1.5 py-0.5 text-xs font-medium text-teal-900 dark:bg-teal-950 dark:text-teal-200">
              {staff.role}
            </span>
          )}
        </span>
        <form action={signOut}>
          <button className="glass-soft rounded-full px-3 py-1 text-zinc-700 transition hover:bg-white/70 dark:text-zinc-300 dark:hover:bg-white/10">
            Sign out
          </button>
        </form>
      </div>
    </>
  );
}
