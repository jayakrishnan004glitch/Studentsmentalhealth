// Mirrors backend/app/schemas (hand-written; keep in sync).

export type Role = "student" | "counsellor" | "admin";
export type AlertStatus = "open" | "acknowledged" | "resolved";
export type SafetySource = "journal" | "questionnaire" | "chat" | "sos";

export type Me = {
  profile: {
    id: string;
    role: Role;
    display_name: string | null;
    pseudonym: string;
  };
};

export type AlertSummary = {
  id: number;
  status: AlertStatus;
  pseudonym: string;
  department: string | null;
  year: number | null;
  sources: SafetySource[];
  categories: string[];
  event_count: number;
  created_at: string;
  last_event_at: string;
  acknowledged_at: string | null;
  acknowledged_by_name: string | null;
  resolved_at: string | null;
};

export type DaySummary = {
  date: string;
  entries: number;
  mood_avg: number | null;
  sleep_avg: number | null;
};

export type AlertDetail = AlertSummary & {
  resolution_note: string | null;
  resolved_by_name: string | null;
  contact: { display_name: string | null; email: string | null } | null;
  mood_days: DaySummary[];
  screenings: {
    instrument: string;
    short_name: string;
    severity_label: string;
    level: number;
    max_level: number;
    item9_flag: boolean;
    created_at: string;
  }[];
  events: { source: SafetySource; categories: string[]; created_at: string }[];
};

export type AdminUser = {
  id: string;
  email: string | null;
  role: Role;
  display_name: string | null;
  pseudonym: string;
  created_at: string;
};

export type AdminSubject = {
  id: number;
  scheme: string;
  code: string;
  name: string;
  link_count: number;
};

export type LinkKind = "notes" | "question_paper" | "syllabus" | "video" | "textbook" | "other";

export type StudyLink = {
  id: number;
  subject_id: number;
  module: number | null;
  kind: LinkKind;
  title: string;
  url: string;
  source_name: string | null;
  active: boolean;
};

export type StaffRequestStatus = "pending" | "approved" | "rejected";

export type StaffRequest = {
  id: number;
  full_name: string;
  designation: string;
  department: string | null;
  status: StaffRequestStatus;
  created_at: string;
  decided_at: string | null;
};

export type AdminStaffRequest = StaffRequest & { user_id: string; email: string | null };

export type KbCategory =
  | "rules"
  | "academics"
  | "exams"
  | "library"
  | "hostel"
  | "facilities"
  | "scholarships"
  | "wellbeing"
  | "other";

export type KbDocument = {
  id: number;
  title: string;
  category: KbCategory;
  source_url: string | null;
  char_count: number;
  chunk_count: number;
  ocr_pages: number;
  verified: boolean;
  verified_at: string | null;
  created_at: string;
};

export type KbHit = {
  document_id: number;
  title: string;
  category: KbCategory;
  content: string;
  similarity: number;
};

export type KbDocumentText = { id: number; title: string; ocr_pages: number; text: string };

export type SignupRequest = {
  user_id: string;
  email: string | null;
  display_name: string | null;
  department: string | null;
  year: number | null;
  status: StaffRequestStatus;
  created_at: string;
  decided_at: string | null;
};
