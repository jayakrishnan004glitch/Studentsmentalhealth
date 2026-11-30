-- Coordinator (counsellor) sign-up with admin approval.
--
-- Anyone can sign up on the web portal and ask for counsellor access. The
-- account stays a plain 'student' profile (no access to student data) until an
-- admin approves the request through the backend, which sets role and audits it.

create type public.staff_request_status as enum ('pending', 'approved', 'rejected');

create table public.staff_requests (
  id           bigint generated always as identity primary key,
  user_id      uuid not null references public.profiles (id) on delete cascade,
  full_name    text not null check (char_length(full_name) between 1 and 80),
  designation  text not null check (char_length(designation) between 1 and 80),
  department   text check (char_length(department) between 1 and 80),
  status       public.staff_request_status not null default 'pending',
  decided_by   uuid references public.profiles (id) on delete set null,
  decided_at   timestamptz,
  created_at   timestamptz not null default now(),
  check ((status = 'pending') = (decided_at is null))
);

create unique index staff_requests_one_pending_per_user
  on public.staff_requests (user_id) where status = 'pending';
create index staff_requests_status_idx on public.staff_requests (status, created_at);

alter table public.staff_requests enable row level security;

create policy "staff_requests: read own"
  on public.staff_requests for select to authenticated
  using ((select auth.uid()) = user_id);

-- No client writes: requests are created by the sign-up trigger below or by
-- the backend, and only the backend decides them.

-- ---------------------------------------------------------------- sign-up hook
-- The portal's sign-up form passes
--   options.data.staff_request = {full_name, designation, department}
-- Creating the request here (not after first sign-in) means it works even
-- when email confirmation is on. The metadata is client-controlled, so it can
-- only ever create a *pending* request; bad input is trimmed or ignored, never
-- allowed to break sign-up.
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  req         jsonb := new.raw_user_meta_data -> 'staff_request';
  full_name   text;
  designation text;
  department  text;
begin
  insert into public.profiles (id) values (new.id);

  if jsonb_typeof(req) = 'object' then
    full_name   := left(nullif(btrim(req ->> 'full_name'), ''), 80);
    designation := left(nullif(btrim(req ->> 'designation'), ''), 80);
    department  := left(nullif(btrim(req ->> 'department'), ''), 80);
    if full_name is not null and designation is not null then
      insert into public.staff_requests (user_id, full_name, designation, department)
      values (new.id, full_name, designation, department);
    end if;
  end if;

  return new;
end;
$$;
