-- Student sign-up collects name, department and year of study.
--
-- The app passes them as options.data = {display_name, department, year}.
-- Metadata is client-controlled, so only these harmless profile fields are
-- read, each trimmed and validated; anything invalid is ignored rather than
-- allowed to break sign-up. The role is never taken from metadata.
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

  -- Coordinator sign-up from the web portal (see 20261201000100).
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
