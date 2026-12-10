import type { SafetySource } from "./types";

const IST: Intl.DateTimeFormatOptions = { timeZone: "Asia/Kolkata" };

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-IN", {
    ...IST,
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-IN", { ...IST, day: "numeric", month: "short" });
}

/** "5 min ago", "3 h ago", "2 d ago". */
export function timeAgo(iso: string, now = Date.now()): string {
  const mins = Math.max(0, Math.round((now - new Date(iso).getTime()) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `${hours} h ago`;
  return `${Math.round(hours / 24)} d ago`;
}

export const SOURCE_LABEL: Record<SafetySource, string> = {
  sos: "Asked for help",
  journal: "Journal note",
  questionnaire: "Questionnaire",
  chat: "Chat",
};

export const CATEGORY_LABEL: Record<string, string> = {
  suicidal_ideation: "Suicidal thoughts",
  self_harm: "Self-harm",
  phq9_item9: "PHQ-9 item 9",
  student_request: "Requested contact",
};

export const categoryLabel = (c: string) => CATEGORY_LABEL[c] ?? c.replaceAll("_", " ");

export const KB_CATEGORY_LABEL: Record<string, string> = {
  rules: "Rules & conduct",
  academics: "Academics",
  exams: "Exams",
  library: "Library",
  hostel: "Hostel",
  facilities: "Facilities",
  scholarships: "Scholarships",
  wellbeing: "Wellbeing",
  other: "Other",
};

export const EXAM_KIND_LABEL: Record<string, string> = {
  series_test: "Series test",
  internal: "Internal",
  assignment: "Assignment",
  lab: "Lab exam",
  end_semester: "End semester",
  other: "Other",
};

export const NOTICE_KIND_LABEL: Record<string, string> = {
  general: "General",
  exam: "Exam",
  event: "Event",
  urgent: "Urgent",
};

/** "09:30:00" -> "9:30 AM" */
export function formatTime(t: string | null): string {
  if (!t) return "";
  const [h, m] = t.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}

export function audienceLabel(dept: string | null, year: number | null): string {
  if (!dept && !year) return "Everyone";
  return [dept ?? "All departments", year ? `Year ${year}` : "all years"].join(" · ");
}
