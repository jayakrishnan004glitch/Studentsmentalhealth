-- Step 4: counsellor alerts (from safety events + SOS) and an audit log.
-- All writes go through the FastAPI backend. Counsellors/admins may READ
-- alerts directly so Supabase Realtime can push changes to the web app.

-- ---------------------------------------------------------------- helpers
-- True when the signed-in user is a counsellor or admin. security definer so
-- RLS policies can call it without granting read access to every profile.
create function public.is_staff() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.profiles
    where id = (select auth.uid()) and role in ('counsellor', 'admin')
  );
$$;

revoke all on function public.is_staff() from public;
grant execute on function public.is_staff() to authenticated;

-- ---------------------------------------------------------------- alerts
create type public.alert_status as enum ('open', 'acknowledged', 'resolved');

-- One alert per student while it is unresolved; further safety events and
-- SOS presses attach to it (event_count, last_event_at) instead of flooding
-- the counsellor queue.
create table public.alerts (
  id               bigint generated always as identity primary key,
  student_id       uuid not null references public.profiles (id) on delete cascade,
  status           public.alert_status not null default 'open',
  -- what raised it, e.g. {journal, sos}; never the student's words
  sources          public.safety_source[] not null check (cardinality(sources) between 1 and 4),
  categories       text[] not null default '{}' check (cardinality(categories) <= 20),
  event_count      integer not null default 1 check (event_count >= 1),
  last_event_at    timestamptz not null default now(),
  acknowledged_by  uuid references public.profiles (id) on delete set null,
  acknowledged_at  timestamptz,
  resolved_by      uuid references public.profiles (id) on delete set null,
  resolved_at      timestamptz,
  resolution_note  text check (char_length(resolution_note) between 1 and 1000),
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  check ((status = 'resolved') = (resolved_at is not null)),
  check (status = 'open' or acknowledged_at is not null or resolved_at is not null)
);

create unique index alerts_one_unresolved_per_student
  on public.alerts (student_id) where status <> 'resolved';
create index alerts_status_last_event_idx
  on public.alerts (status, last_event_at desc, id desc);

create trigger alerts_set_updated_at
  before update on public.alerts
  for each row execute function public.set_updated_at();

alter table public.safety_events
  add column alert_id bigint references public.alerts (id) on delete set null;
create index safety_events_alert_idx on public.safety_events (alert_id, created_at desc);

-- ---------------------------------------------------------------- audit log
-- Append-only record of staff actions on sensitive data.
create table public.audit_log (
  id          bigint generated always as identity primary key,
  actor_id    uuid references public.profiles (id) on delete set null,
  action      text not null check (action ~ '^[a-z_]+\.[a-z_]+$'),  -- e.g. alert.viewed
  target_type text not null check (char_length(target_type) between 1 and 40),
  target_id   text not null check (char_length(target_id) between 1 and 64),
  detail      jsonb not null default '{}',
  created_at  timestamptz not null default now()
);

create index audit_log_target_idx on public.audit_log (target_type, target_id, created_at desc);

-- ---------------------------------------------------------------- RLS
alter table public.alerts enable row level security;
alter table public.audit_log enable row level security;

create policy "alerts: staff read"
  on public.alerts for select to authenticated
  using ((select public.is_staff()));

-- audit_log: no policies, so clients cannot read or write it at all.

-- ---------------------------------------------------------------- realtime
-- Supabase creates this publication; plain Postgres (tests) does not have it.
do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    alter publication supabase_realtime add table public.alerts;
  end if;
end $$;
