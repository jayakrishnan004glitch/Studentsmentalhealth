import type { Metadata } from "next";
import Link from "next/link";

import { SignupForm } from "./signup-form";

export const metadata: Metadata = { title: "Coordinator sign up" };

export default function SignupPage() {
  return (
    <main className="flex flex-1 items-center justify-center px-4 py-16">
      <div className="glass rise-in w-full max-w-md rounded-3xl p-8">
        <Link href="/" className="text-sm text-zinc-500 hover:underline">
          ← MH Companion
        </Link>
        <h1 className="mt-4 text-2xl font-semibold tracking-tight">Coordinator sign up</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          For college counsellors and wellbeing coordinators. An admin checks every request
          before you can see any student alerts.
        </p>
        <SignupForm />
        <p className="mt-6 text-center text-sm text-zinc-600 dark:text-zinc-400">
          Already approved?{" "}
          <Link href="/login" className="font-medium text-teal-700 hover:underline dark:text-teal-400">
            Sign in
          </Link>
        </p>
      </div>
    </main>
  );
}
