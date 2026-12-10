-- Direct messages between a student and the college coordinator team.
--
-- One thread per student. Staff (counsellors/coordinators, admins) read all
-- threads; a student reads only their own. All writes go through the backend
-- (which also runs the safety rules on student messages). dm_messages is in
-- the Realtime publication so the web inbox updates live.

create table public.dm_threads (
  student_id            uuid primary key references public.profiles (id) on delete cascade,
  created_at            timestamptz not null default now(),
  last_message_at       timestamptz not null default now(),
  student_last_read_at  timestamptz not null default now(),
  staff_last_read_at    timestamptz not null default 'epoch'
);
create index dm_threads_recent_idx on public.dm_threads (last_message_at desc);

create table public.dm_messages (
  id          bigint generated always as identity primary key,
  student_id  uuid not null references public.dm_threads (student_id) on delete cascade,
  sender_id   uuid references public.profiles (id) on delete set null,
  from_staff  boolean not null,
  body        text not null check (char_length(body) between 1 and 2000),
  flagged     boolean not null default false,  -- matched the safety rules
  created_at  timestamptz not null default now()
);
create index dm_messages_thread_idx on public.dm_messages (student_id, id);

alter table public.dm_threads enable row level security;
alter table public.dm_messages enable row level security;

create policy "dm_threads: staff read" on public.dm_threads
  for select to authenticated using ((select public.is_staff()));
create policy "dm_threads: read own" on public.dm_threads
  for select to authenticated using ((select auth.uid()) = student_id);
create policy "dm_messages: staff read" on public.dm_messages
  for select to authenticated using ((select public.is_staff()));
create policy "dm_messages: read own" on public.dm_messages
  for select to authenticated using ((select auth.uid()) = student_id);

do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    alter publication supabase_realtime add table public.dm_messages;
  end if;
end $$;
