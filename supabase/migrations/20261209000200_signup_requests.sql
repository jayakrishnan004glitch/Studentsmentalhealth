-- Student sign-up approval (demo flow, no email verification).
--
-- Every new student account gets a pending signup_requests row. Until a
-- counsellor/coordinator or admin approves it in the web app, the backend
-- refuses the student's data routes and the app shows "request pending".
-- Accounts that existed before this migration have no row: they count as
-- approved. Coordinator sign-ups use staff_requests instead.

create table public.signup_requests (
  user_id     uuid primary key references public.profiles (id) on delete cascade,
  status      public.staff_request_status not null default 'pending',
  decided_by  uuid references public.profiles (id) on delete set null,
  decided_at  timestamptz,
  created_at  timestamptz not null default now(),
  check ((status = 'pending') = (decided_at is null))
);

create index signup_requests_status_idx on public.signup_requests (status, created_at);

alter table public.signup_requests enable row level security;

-- Staff read requests (needed for Realtime); students read their own.
create policy "signup_requests: staff read"
  on public.signup_requests for select to authenticated
  using ((select public.is_staff()));
create policy "signup_requests: read own"
  on public.signup_requests for select to authenticated
  using ((select auth.uid()) = user_id);

do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    alter publication supabase_realtime add table public.signup_requests;
  end if;
end $$;

-- Sign-up hook: profile fields + coordinator request (as before), and now a
-- pending approval request for every student sign-up.
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  meta        jsonb := coalesce(new.raw_user_meta_data, '{}'::jsonb);
  req         jsonb := meta -> 'staff_request';
  v_name      text  := left(nullif(btrim(meta ->> 'display_name'), ''), 50);
  v_dept      text  := left(nullif(btrim(meta ->> 'department'), ''), 80);
  v_year      smallint;
  full_name   text;
  designation text;
  department  text;
begin
  if (meta ->> 'year') ~ '^[1-6]$' then
    v_year := (meta ->> 'year')::smallint;
  end if;

  insert into public.profiles (id, display_name, department, year)
  values (new.id, v_name, v_dept, v_year);

  if jsonb_typeof(req) = 'object' then
    -- Coordinator sign-up from the web portal (see 20261201000100).
    full_name   := left(nullif(btrim(req ->> 'full_name'), ''), 80);
    designation := left(nullif(btrim(req ->> 'designation'), ''), 80);
    department  := left(nullif(btrim(req ->> 'department'), ''), 80);
    if full_name is not null and designation is not null then
      insert into public.staff_requests (user_id, full_name, designation, department)
      values (new.id, full_name, designation, department);
    end if;
  else
    insert into public.signup_requests (user_id) values (new.id);
  end if;

  return new;
end;
$$;
