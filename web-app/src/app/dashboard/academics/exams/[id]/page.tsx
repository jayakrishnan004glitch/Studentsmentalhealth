import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Card, Chip, NotAuthorised, Skeleton } from "@/components/ui";
import { api, ApiError, getStaff } from "@/lib/api";
import { EXAM_KIND_LABEL, formatDate } from "@/lib/format";
import type { Exam, MarkRow } from "@/lib/types";

import { ExamFlagButton, MarksForm } from "../../forms";

export const metadata: Metadata = { title: "Marks" };

export default function ExamPage({ params }: PageProps<"/dashboard/academics/exams/[id]">) {
  return (
    <Suspense fallback={<Skeleton rows={4} />}>
      <ExamMarks params={params} />
    </Suspense>
  );
}

async function ExamMarks({ params }: Pick<PageProps<"/dashboard/academics/exams/[id]">, "params">) {
  if (!(await getStaff())) return <NotAuthorised what="academics" />;
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id < 1) notFound();
  let rows: MarkRow[];
  try {
    rows = await api<MarkRow[]>(`/academics/exams/${id}/marks`);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }
  const exam = (await api<Exam[]>("/academics/exams")).find((e) => e.id === id);
  if (!exam) notFound();

  return (
    <div className="space-y-6">
      <Link href={`/dashboard/academics/courses/${exam.course_id}`} className="text-sm text-zinc-500 hover:underline">
        ← {exam.course_code} {exam.course_name}
      </Link>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">{exam.title}</h1>
        <Chip>{EXAM_KIND_LABEL[exam.kind]}</Chip>
        <Chip>{formatDate(exam.exam_date)}</Chip>
        {exam.class_average !== null && <Chip>Class average {exam.class_average}</Chip>}
      </div>
      <Card>
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="font-medium">Marks</h2>
          <span className="text-xs text-zinc-500">
            {exam.results_published
              ? "Results are published: students can see their marks."
              : "Draft: students cannot see these marks until you publish results."}
          </span>
          <div className="ml-auto">
            {exam.results_published ? (
              <ExamFlagButton examId={exam.id} field="results_published" value={false}>
                Hide results
              </ExamFlagButton>
            ) : (
              <ExamFlagButton examId={exam.id} field="results_published" value primary>
                Publish results to students
              </ExamFlagButton>
            )}
          </div>
        </div>
        <MarksForm examId={exam.id} maxMarks={exam.max_marks} rows={rows} />
      </Card>
    </div>
  );
}
