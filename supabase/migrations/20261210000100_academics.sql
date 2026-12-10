-- Academics: courses, attendance, exams + timetable, marks, notices.
--
-- A "class" is department + year, matched against the student's profile
-- (case-insensitive). Counsellors/coordinators and admins manage everything
-- through the backend. Students see only their own attendance and marks,
-- published exams and published results, and notices for their class.
-- All access goes through the backend; clients have no direct policies.

create type public.exam_kind as enum (
  'series_test', 'internal', 'assignment', 'lab', 'end_semester', 'other'
);
create type public.notice_kind as enum ('general', 'exam', 'event', 'urgent');

create table public.courses (
  id          bigint generated always as identity primary key,
  code        text not null check (code ~ '^[A-Z0-9 -]{2,20}$'),
  name        text not null check (char_length(name) between 1 and 120),
  department  text not null check (department ~ '^[A-Z0-9 &-]{1,20}$'),
  year        smallint not null check (year between 1 and 6),
  created_by  uuid references public.profiles (id) on delete set null,
  created_at  timestamptz not null default now(),
  unique (department, year, code)
);

create table public.attendance_sessions (
  id          bigint generated always as identity primary key,
  course_id   bigint not null references public.courses (id) on delete cascade,
  held_on     date not null,
  period      smallint not null default 1 check (period between 1 and 8),
  created_by  uuid references public.profiles (id) on delete set null,
  created_at  timestamptz not null default now(),
  unique (course_id, held_on, period)
);

create table public.attendance_records (
  session_id  bigint not null references public.attendance_sessions (id) on delete cascade,
  student_id  uuid not null references public.profiles (id) on delete cascade,
  present     boolean not null,
  primary key (session_id, student_id)
);
create index attendance_records_student_idx on public.attendance_records (student_id);

create table public.exams (
  id                 bigint generated always as identity primary key,
  course_id          bigint not null references public.courses (id) on delete cascade,
  title              text not null check (char_length(title) between 1 and 120),
  kind               public.exam_kind not null default 'series_test',
  max_marks          numeric(6,2) not null check (max_marks > 0 and max_marks <= 1000),
  exam_date          date not null,
  start_time         time,
  end_time           time,
  venue              text check (char_length(venue) between 1 and 80),
  -- timetable visible to students
  published          boolean not null default false,
  -- marks visible to students
  results_published  boolean not null default false,
  created_by         uuid references public.profiles (id) on delete set null,
  created_at         timestamptz not null default now(),
  check (end_time is null or start_time is null or end_time > start_time),
  check (not results_published or published)
);
create index exams_course_date_idx on public.exams (course_id, exam_date);

create table public.exam_marks (
  exam_id     bigint not null references public.exams (id) on delete cascade,
  student_id  uuid not null references public.profiles (id) on delete cascade,
  marks       numeric(6,2) check (marks >= 0),
  absent      boolean not null default false,
  updated_at  timestamptz not null default now(),
  primary key (exam_id, student_id),
  check (absent or marks is not null)
);
create index exam_marks_student_idx on public.exam_marks (student_id);

create table public.notices (
  id          bigint generated always as identity primary key,
  title       text not null check (char_length(title) between 1 and 120),
  body        text not null check (char_length(body) between 1 and 4000),
  kind        public.notice_kind not null default 'general',
  -- null = everyone
  department  text check (department ~ '^[A-Z0-9 &-]{1,20}$'),
  year        smallint check (year between 1 and 6),
  exam_id     bigint references public.exams (id) on delete cascade,
  created_by  uuid references public.profiles (id) on delete set null,
  created_at  timestamptz not null default now()
);
create index notices_created_idx on public.notices (created_at desc);

alter table public.courses enable row level security;
alter table public.attendance_sessions enable row level security;
alter table public.attendance_records enable row level security;
alter table public.exams enable row level security;
alter table public.exam_marks enable row level security;
alter table public.notices enable row level security;
-- No policies: backend only.
