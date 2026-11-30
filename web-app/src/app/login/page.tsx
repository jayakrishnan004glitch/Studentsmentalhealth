import type { Metadata } from "next";
import Link from "next/link";

import { LoginForm } from "./login-form";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <main className="flex flex-1 items-center justify-center px-4 py-16">
      <div className="glass rise-in w-full max-w-sm rounded-3xl p-8">
        <Link href="/" className="text-sm text-zinc-500 hover:underline">
          ← MH Companion
        </Link>
        <h1 className="mt-4 text-2xl font-semibold tracking-tight">Counsellor portal</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          For counsellors, coordinators and admins.
        </p>
        <LoginForm />
        <p className="mt-6 text-center text-sm text-zinc-600 dark:text-zinc-400">
          New coordinator?{" "}
          <Link href="/signup" className="font-medium text-teal-700 hover:underline dark:text-teal-400">
            Request access
          </Link>
        </p>
      </div>
    </main>
  );
}
