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

export type ExamKind = "series_test" | "internal" | "assignment" | "lab" | "end_semester" | "other";
export type NoticeKind = "general" | "exam" | "event" | "urgent";

export type Course = {
  id: number;
  code: string;
  name: string;
  department: string;
  year: number;
  students: number;
  sessions: number;
  attendance_pct: number | null;
};

export type RosterStudent = {
  student_id: string;
  name: string | null;
  email: string | null;
  attended: number;
  total: number;
  attendance_pct: number | null;
};

export type AttendanceSession = {
  id: number;
  held_on: string;
  period: number;
  present: number;
  total: number;
};

export type Exam = {
  id: number;
  course_id: number;
  course_code: string;
  course_name: string;
  department: string;
  year: number;
  title: string;
  kind: ExamKind;
  max_marks: number;
  exam_date: string;
  start_time: string | null;
  end_time: string | null;
  venue: string | null;
  published: boolean;
  results_published: boolean;
  marks_entered: number;
  class_average: number | null;
};

export type MarkRow = {
  student_id: string;
  name: string | null;
  email: string | null;
  marks: number | null;
  absent: boolean;
};

export type Notice = {
  id: number;
  title: string;
  body: string;
  kind: NoticeKind;
  department: string | null;
  year: number | null;
  created_at: string;
};

export type AcademicsOverview = {
  students: number;
  courses: number;
  attendance_pct: number | null;
  below_75: number;
  upcoming_exams: Exam[];
  recent_notices: Notice[];
};

export type DmMessage = {
  id: number;
  from_staff: boolean;
  sender_name: string | null;
  body: string;
  flagged: boolean;
  created_at: string;
};

export type DmThread = {
  student_id: string;
  name: string | null;
  email: string | null;
  department: string | null;
  year: number | null;
  last_message: string | null;
  last_from_staff: boolean | null;
  last_message_at: string;
  unread: number;
};

export type StudentRow = {
  student_id: string;
  name: string | null;
  email: string | null;
  department: string | null;
  year: number | null;
  approval: string;
  attendance_pct: number | null;
  created_at: string;
};

export type StudentAcademics = {
  department: string | null;
  year: number | null;
  attendance: {
    course_id: number;
    code: string;
    name: string;
    attended: number;
    total: number;
    attendance_pct: number | null;
  }[];
  marks: {
    exam_id: number;
    title: string;
    kind: ExamKind;
    course_code: string;
    course_name: string;
    exam_date: string;
    max_marks: number;
    marks: number | null;
    absent: boolean;
    class_average: number | null;
  }[];
  timetable: Exam[];
  notices: Notice[];
};

export type StudentRecord = StudentRow & { academics: StudentAcademics; unread_messages: number };
