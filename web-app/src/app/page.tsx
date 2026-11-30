import Link from "next/link";

import { Card } from "@/components/ui";

const FEATURES = [
  {
    title: "Mood & sleep journal",
    body: "Students log how they feel in a few taps and see their own trends over weeks.",
  },
  {
    title: "Check-in questionnaires",
    body: "PHQ-9, GAD-7 and DASS-21 screenings, clearly marked as screening, not diagnosis.",
  },
  {
    title: "Help when it matters",
    body: "Crisis language and a one-tap SOS reach the college counsellor team straight away.",
  },
  {
    title: "KTU study material",
    body: "Notes and question papers for the student's own scheme, branch and semester.",
  },
];

/** Public landing page (fully static). */
export default function Home() {
  return (
    <div className="flex flex-1 flex-col">
      <header className="mx-auto flex w-full max-w-5xl items-center justify-between px-4 py-5">
        <span className="font-semibold tracking-tight">MH Companion</span>
        <nav className="flex items-center gap-2">
          <Link
            href="/signup"
            className="rounded-full px-4 py-2 text-sm font-medium text-zinc-700 transition hover:bg-white/50 dark:text-zinc-300 dark:hover:bg-white/10"
          >
            Coordinator sign up
          </Link>
          <Link
            href="/login"
            className="glass-soft rounded-full px-4 py-2 text-sm font-medium text-teal-800 transition hover:bg-white/70 dark:text-teal-300 dark:hover:bg-white/10"
          >
            Sign in
          </Link>
        </nav>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4">
        <section className="rise-in py-14 sm:py-24">
          <p className="text-sm font-medium text-teal-700 dark:text-teal-400">
            Mangalam College of Engineering · Final-year project
          </p>
          <h1 className="mt-3 max-w-2xl bg-gradient-to-br from-zinc-900 via-teal-800 to-indigo-700 bg-clip-text text-4xl font-semibold tracking-tight text-transparent sm:text-6xl dark:from-white dark:via-teal-200 dark:to-indigo-300">
            A calm companion for student wellbeing.
          </h1>
          <p className="mt-5 max-w-2xl text-lg text-zinc-600 dark:text-zinc-400">
            MH Companion helps students notice how they are doing and reach the right person when
            things get hard. It supports wellbeing; it does not replace professional help.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              href="/login"
              className="btn-liquid rounded-full px-6 py-3 text-sm font-medium"
            >
              Open counsellor portal
            </Link>
            <a
              href="#students"
              className="glass-soft rounded-full px-6 py-3 text-sm font-medium transition hover:bg-white/70 dark:hover:bg-white/10"
            >
              I am a student
            </a>
          </div>
        </section>

        <section className="grid gap-4 pb-14 sm:grid-cols-2">
          {FEATURES.map((f) => (
            <Card key={f.title} className="depth-hover">
              <h2 className="font-medium">{f.title}</h2>
              <p className="mt-1.5 text-sm text-zinc-600 dark:text-zinc-400">{f.body}</p>
            </Card>
          ))}
        </section>

        <section id="students" className="grid gap-4 pb-16 sm:grid-cols-2">
          <Card>
            <h2 className="font-medium">For students</h2>
            <p className="mt-1.5 text-sm text-zinc-600 dark:text-zinc-400">
              Use the MH Companion app on your phone. Sign up with your college email; you will be
              asked for consent before anything is stored.
            </p>
          </Card>
          <Card>
            <h2 className="font-medium">Privacy first</h2>
            <p className="mt-1.5 text-sm text-zinc-600 dark:text-zinc-400">
              Counsellors see a pseudonym, mood averages and screening levels, never journal
              text. Contact details are shared only if the student allows it, and every view is
              logged.
            </p>
          </Card>
        </section>

        <section className="glass mb-16 rounded-3xl p-5 text-sm">
          <strong>Need help right now?</strong> Tele-MANAS: 14416 (free, 24×7). In an emergency,
          call 112.
        </section>
      </main>

      <footer className="glass-strong py-6 text-center text-xs text-zinc-500">
        MH Companion · a supportive screening tool, not a diagnostic one.
      </footer>
    </div>
  );
}
