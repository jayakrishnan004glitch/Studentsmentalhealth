import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { Card, Chip, inputClass, NotAuthorised, secondaryButtonClass, Skeleton } from "@/components/ui";
import { api, getAdmin } from "@/lib/api";
import type { AdminSubject, StudyLink } from "@/lib/types";

import { AddLinkForm, ToggleLinkButton } from "./link-forms";

export const metadata: Metadata = { title: "Study links" };

export default function StudyAdminPage({ searchParams }: PageProps<"/dashboard/admin/study">) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">KTU study links</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          Link to material hosted elsewhere (https only); never upload copies. Subjects are added
          in bulk from <code className="text-xs">data/ktu/subjects.csv</code>.
        </p>
      </div>
      <Suspense fallback={<Skeleton rows={4} />}>
        <StudyAdmin searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function StudyAdmin({ searchParams }: Pick<PageProps<"/dashboard/admin/study">, "searchParams">) {
  if (!(await getAdmin())) return <NotAuthorised what="study link management" />;
  const sp = await searchParams;
  const q = typeof sp.q === "string" ? sp.q : "";
  const selected = typeof sp.subject === "string" ? Number(sp.subject) : null;
  const subjects = await api<AdminSubject[]>(
    `/admin/study/subjects?${new URLSearchParams(q ? { q } : {})}`,
  );
  const subject = subjects.find((s) => s.id === selected) ?? null;
  const links = subject
    ? await api<StudyLink[]>(`/admin/study/subjects/${subject.id}/links`)
    : [];

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <div className="space-y-3 lg:col-span-2">
        <form className="flex gap-2" role="search">
          <input
            name="q"
            defaultValue={q}
            placeholder="Subject code or name"
            className={inputClass}
          />
          <button className={secondaryButtonClass}>Search</button>
        </form>
        {subjects.length === 0 ? (
          <Card>
            <p className="text-sm text-zinc-600 dark:text-zinc-400">
              No subjects found. Import them first:
            </p>
            <pre className="glass-soft mt-2 overflow-x-auto rounded-xl p-2 text-xs">
              cd backend{"\n"}.venv/bin/python -m scripts.import_study \{"\n"}  --subjects
              ../data/ktu/subjects.csv --links ../data/ktu/links.csv
            </pre>
          </Card>
        ) : (
          <ul className="space-y-2">
            {subjects.map((s) => (
              <li key={s.id}>
                <Link
                  href={`?${new URLSearchParams({ ...(q ? { q } : {}), subject: String(s.id) })}`}
                  className={`block rounded-2xl px-3 py-2 text-sm ${
                    s.id === selected
                      ? "glass ring-2 ring-teal-500/60"
                      : "glass-soft depth-hover"
                  }`}
                >
                  <span className="font-mono font-medium">{s.code}</span>{" "}
                  <span className="text-zinc-500">({s.scheme})</span>
                  <span className="block">{s.name}</span>
                  <span className="text-xs text-zinc-500">{s.link_count} links</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="lg:col-span-3">
        {subject ? (
          <div className="space-y-6">
            <Card>
              <h2 className="font-medium">
                <span className="font-mono">{subject.code}</span> · {subject.name}
              </h2>
              {links.length === 0 ? (
                <p className="mt-2 text-sm text-zinc-500">No links yet.</p>
              ) : (
                <ul className="mt-3 divide-y divide-white/60 dark:divide-white/10">
                  {links.map((l) => (
                    <li key={l.id} className="flex flex-wrap items-center gap-2 py-3 text-sm">
                      <Chip>{l.module ? `Module ${l.module}` : "Whole subject"}</Chip>
                      <Chip>{l.kind.replace("_", " ")}</Chip>
                      <a
                        href={l.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className={`min-w-0 flex-1 truncate underline ${l.active ? "text-teal-700 dark:text-teal-400" : "text-zinc-400 line-through"}`}
                      >
                        {l.title}
                      </a>
                      <ToggleLinkButton id={l.id} active={l.active} />
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card>
              <h2 className="font-medium">Add a link</h2>
              <AddLinkForm subjectId={subject.id} />
            </Card>
          </div>
        ) : (
          <Card>
            <p className="text-sm text-zinc-500">Pick a subject to see and add its links.</p>
          </Card>
        )}
      </div>
    </div>
  );
}
