import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { Card, Chip, inputClass, NotAuthorised, secondaryButtonClass, Skeleton } from "@/components/ui";
import { api, getStaff } from "@/lib/api";
import { formatDate, KB_CATEGORY_LABEL } from "@/lib/format";
import type { KbDocument, KbDocumentText, KbHit } from "@/lib/types";

import { DeleteDocButton, UploadForm, VerifyButton } from "./kb-forms";

export const metadata: Metadata = { title: "Knowledge base" };

export default function KbPage({ searchParams }: PageProps<"/dashboard/kb">) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Knowledge base</h1>
        <p className="mt-1 max-w-3xl text-sm text-zinc-600 dark:text-zinc-400">
          College documents the student chatbot answers from: rules and regulations, library,
          exams, hostel and more. Upload the official text, check it, then mark it{" "}
          <strong>verified</strong>. The chatbot never uses unverified documents.
        </p>
      </div>
      <Suspense fallback={<Skeleton rows={4} />}>
        <Kb searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function Kb({ searchParams }: Pick<PageProps<"/dashboard/kb">, "searchParams">) {
  if (!(await getStaff())) return <NotAuthorised what="the knowledge base" />;
  const sp = await searchParams;
  const q = typeof sp.q === "string" ? sp.q.trim() : "";
  const viewId = typeof sp.view === "string" ? Number(sp.view) : NaN;
  const [docs, hits, preview] = await Promise.all([
    api<KbDocument[]>("/kb/documents"),
    q.length >= 2 ? api<KbHit[]>(`/kb/search?${new URLSearchParams({ q })}`) : null,
    Number.isInteger(viewId) && viewId > 0
      ? api<KbDocumentText>(`/kb/documents/${viewId}/text`).catch(() => null)
      : null,
  ]);
  const pending = docs.filter((d) => !d.verified).length;

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <div className="space-y-6 lg:col-span-3">
        <Card className="overflow-x-auto p-0">
          <div className="flex items-center justify-between px-5 pt-5">
            <h2 className="font-medium">Documents</h2>
            {pending > 0 && (
              <span className="rounded-full bg-amber-500 px-2 py-0.5 text-xs font-semibold text-white">
                {pending} to verify
              </span>
            )}
          </div>
          {docs.length === 0 ? (
            <p className="px-5 pt-2 pb-5 text-sm text-zinc-500">
              No documents yet. Start with the student handbook, library rules and KTU academic
              regulations.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-white/60 dark:divide-white/10">
              {docs.map((d) => (
                <li key={d.id} className="flex flex-wrap items-center gap-x-3 gap-y-2 px-5 py-3 text-sm">
                  <div className="min-w-0 flex-1">
                    <p className="font-medium">
                      {d.source_url ? (
                        <a href={d.source_url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                          {d.title}
                        </a>
                      ) : (
                        d.title
                      )}
                    </p>
                    <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-zinc-500">
                      <Chip>{KB_CATEGORY_LABEL[d.category]}</Chip>
                      {d.chunk_count} passages · {Math.round(d.char_count / 1000)}k characters ·
                      added {formatDate(d.created_at)}
                      {d.ocr_pages > 0 && (
                        <span
                          className="rounded-full bg-sky-100 px-2 py-0.5 font-medium text-sky-900 dark:bg-sky-950 dark:text-sky-200"
                          title="Read from scanned pages with OCR. Check the text for misread words before verifying."
                        >
                          OCR · {d.ocr_pages} {d.ocr_pages === 1 ? "page" : "pages"} · proofread
                        </span>
                      )}
                    </p>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ${
                      d.verified
                        ? "bg-emerald-100 text-emerald-800 ring-emerald-200 dark:bg-emerald-950 dark:text-emerald-200 dark:ring-emerald-900"
                        : "bg-amber-100 text-amber-900 ring-amber-200 dark:bg-amber-950 dark:text-amber-200 dark:ring-amber-900"
                    }`}
                  >
                    {d.verified ? "Verified · in use" : "Not verified"}
                  </span>
                  <Link
                    href={`?${new URLSearchParams({ ...(q ? { q } : {}), view: String(d.id) })}#preview`}
                    className="glass-soft rounded-full px-3 py-1 text-xs text-zinc-700 dark:text-zinc-300"
                  >
                    View text
                  </Link>
                  <VerifyButton id={d.id} verified={d.verified} />
                  <DeleteDocButton id={d.id} title={d.title} />
                </li>
              ))}
            </ul>
          )}
        </Card>

        {preview && (
          <Card>
            <div id="preview" className="flex flex-wrap items-center gap-2">
              <h2 className="font-medium">Text of “{preview.title}”</h2>
              <Link href={q ? `?${new URLSearchParams({ q })}` : "?"} className="ml-auto text-xs text-zinc-500 hover:underline">
                Close
              </Link>
            </div>
            {preview.ocr_pages > 0 && (
              <p className="mt-2 rounded-xl bg-sky-50 p-3 text-xs text-sky-950 dark:bg-sky-950/50 dark:text-sky-100">
                {preview.ocr_pages} {preview.ocr_pages === 1 ? "page was" : "pages were"} read by
                OCR. Look for misread numbers, dates and fines. If something is wrong, delete the
                document and paste the corrected text instead.
              </p>
            )}
            <pre className="glass-soft mt-3 max-h-[28rem] overflow-auto rounded-2xl p-4 font-sans text-sm whitespace-pre-wrap">
              {preview.text}
            </pre>
            <p className="mt-2 text-xs text-zinc-500">
              Passages are separated by “---”; neighbouring passages overlap a little on purpose.
            </p>
          </Card>
        )}

        <Card>
          <h2 className="font-medium">Try a question</h2>
          <p className="mt-1 text-xs text-zinc-500">
            Shows the passages the chatbot would read before answering (verified documents only).
          </p>
          <form className="mt-3 flex gap-2" role="search">
            <input
              name="q"
              defaultValue={q}
              placeholder="e.g. What is the fine for a late library book?"
              className={inputClass}
            />
            <button className={secondaryButtonClass}>Search</button>
          </form>
          {hits && (
            <ol className="mt-4 space-y-3">
              {hits.length === 0 && (
                <li className="text-sm text-zinc-500">No verified passage matches this question.</li>
              )}
              {hits.map((hit, i) => (
                <li key={i} className="glass-soft rounded-2xl p-3 text-sm">
                  <p className="flex items-center gap-2 text-xs text-zinc-500">
                    <span className="font-semibold text-zinc-800 dark:text-zinc-200">[{i + 1}]</span>
                    {hit.title}
                    <span
                      className={`ml-auto font-mono ${hit.similarity >= 0.6 ? "text-emerald-700 dark:text-emerald-400" : ""}`}
                      title="Similarity to the question (0 to 1). Around 0.6 or more is a good match."
                    >
                      {hit.similarity.toFixed(2)}
                    </span>
                  </p>
                  <p className="mt-1.5 line-clamp-4 whitespace-pre-line">{hit.content}</p>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>

      <div className="lg:col-span-2">
        <Card>
          <h2 className="font-medium">Add a document</h2>
          <p className="mt-1 text-xs text-zinc-500">
            Use official, current text only. Scanned PDFs are read with OCR (English only, up to
            60 scanned pages): proofread them with “View text” before verifying.
          </p>
          <UploadForm />
        </Card>
      </div>
    </div>
  );
}
