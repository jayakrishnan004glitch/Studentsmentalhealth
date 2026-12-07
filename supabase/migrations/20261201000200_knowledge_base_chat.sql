-- Step 5: college knowledge base (RAG) + student chat.
--
-- kb_documents / kb_chunks: college rules, library, exams, hostel... uploaded
-- by counsellors/admins in the web portal. Chunks are embedded locally with
-- BAAI/bge-small-en-v1.5 (384 dims). Only VERIFIED documents are retrievable.
-- conversations / chat_messages: a student's chats with the companion.
-- All writes go through the backend; clients only read their own chats.

create schema if not exists extensions;
create extension if not exists vector with schema extensions;

-- ---------------------------------------------------------------- knowledge base
create type public.kb_category as enum (
  'rules',        -- code of conduct, discipline, anti-ragging, dress code
  'academics',    -- attendance, KTU regulations, credits, internal marks
  'exams',        -- exam rules, revaluation, supplementary exams
  'library',      -- timings, borrowing limits, fines, e-resources
  'hostel',       -- hostel and mess rules
  'facilities',   -- transport, canteen, labs, sports, Wi-Fi
  'scholarships', -- fee concessions, scholarships
  'wellbeing',    -- counselling service, coping guides, helplines
  'other'
);

create table public.kb_documents (
  id           bigint generated always as identity primary key,
  title        text not null check (char_length(title) between 1 and 200),
  category     public.kb_category not null,
  source_url   text check (source_url ~ '^https?://' and char_length(source_url) <= 2048),
  char_count   integer not null default 0 check (char_count >= 0),
  chunk_count  integer not null default 0 check (chunk_count >= 0),
  verified     boolean not null default false,
  verified_by  uuid references public.profiles (id) on delete set null,
  verified_at  timestamptz,
  uploaded_by  uuid references public.profiles (id) on delete set null,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  check (verified = (verified_at is not null))
);

create trigger kb_documents_set_updated_at
  before update on public.kb_documents
  for each row execute function public.set_updated_at();

create table public.kb_chunks (
  id          bigint generated always as identity primary key,
  document_id bigint not null references public.kb_documents (id) on delete cascade,
  ord         integer not null check (ord >= 0),
  content     text not null check (char_length(content) between 1 and 4000),
  embedding   extensions.vector(384) not null,
  tsv         tsvector generated always as (to_tsvector('english'::regconfig, content)) stored,
  unique (document_id, ord)
);

create index kb_chunks_embedding_idx
  on public.kb_chunks using hnsw (embedding extensions.vector_cosine_ops);
create index kb_chunks_tsv_idx on public.kb_chunks using gin (tsv);

-- Hybrid retrieval: vector similarity + full-text, merged with reciprocal-rank
-- fusion (k = 60). Verified documents only. `similarity` (cosine, 0..1) lets
-- the caller tell "nothing relevant" apart from "best of a bad lot".
create function public.match_kb_chunks(
  query_embedding extensions.vector(384),
  query_text      text,
  match_count     integer default 5,
  categories      public.kb_category[] default null
)
returns table (
  chunk_id    bigint,
  document_id bigint,
  title       text,
  category    public.kb_category,
  source_url  text,
  content     text,
  similarity  double precision,
  score       double precision
)
language sql stable set search_path = '' as $$
  with eligible as (
    select c.id, c.embedding, c.tsv
    from public.kb_chunks c
    join public.kb_documents d on d.id = c.document_id
    where d.verified and (categories is null or d.category = any (categories))
  ),
  semantic as (
    select e.id,
           row_number() over (
             order by e.embedding operator(extensions.<=>) query_embedding
           ) as r
    from eligible e
    order by e.embedding operator(extensions.<=>) query_embedding
    limit 30
  ),
  keyword as (
    select e.id, row_number() over (order by ts_rank_cd(e.tsv, q) desc) as r
    from eligible e, websearch_to_tsquery('english'::regconfig, query_text) q
    where e.tsv @@ q
    order by ts_rank_cd(e.tsv, q) desc
    limit 30
  ),
  fused as (
    select u.id, sum(1.0 / (60 + u.r)) as score
    from (select * from semantic union all select * from keyword) u
    group by u.id
  )
  select c.id, c.document_id, d.title, d.category, d.source_url, c.content,
         1 - (c.embedding operator(extensions.<=>) query_embedding) as similarity,
         f.score::double precision
  from fused f
  join public.kb_chunks c on c.id = f.id
  join public.kb_documents d on d.id = c.document_id
  order by f.score desc, c.id
  limit greatest(1, least(match_count, 20));
$$;

revoke all on function public.match_kb_chunks(extensions.vector, text, integer, public.kb_category[])
  from public, anon, authenticated;

-- ---------------------------------------------------------------- chat
create type public.chat_role as enum ('user', 'assistant');

create table public.conversations (
  id              bigint generated always as identity primary key,
  user_id         uuid not null references public.profiles (id) on delete cascade,
  title           text not null default 'New chat' check (char_length(title) between 1 and 80),
  created_at      timestamptz not null default now(),
  last_message_at timestamptz not null default now()
);

create index conversations_user_recent_idx
  on public.conversations (user_id, last_message_at desc, id desc);

create table public.chat_messages (
  id              bigint generated always as identity primary key,
  conversation_id bigint not null references public.conversations (id) on delete cascade,
  role            public.chat_role not null,
  content         text not null check (char_length(content) between 1 and 8000),
  -- [{document_id, title, category, source_url}] cited by an assistant reply
  sources         jsonb not null default '[]',
  -- the safety rules matched this user message (crisis reply was sent instead
  -- of an AI reply); only the flag is kept here, categories are in safety_events
  flagged         boolean not null default false,
  created_at      timestamptz not null default now()
);

create index chat_messages_conversation_idx on public.chat_messages (conversation_id, id);

-- ---------------------------------------------------------------- RLS
alter table public.kb_documents enable row level security;
alter table public.kb_chunks enable row level security;
alter table public.conversations enable row level security;
alter table public.chat_messages enable row level security;

-- Knowledge base: backend only (no client policies).

create policy "conversations: read own"
  on public.conversations for select to authenticated
  using ((select auth.uid()) = user_id);

create policy "chat_messages: read own"
  on public.chat_messages for select to authenticated
  using (exists (
    select 1 from public.conversations c
    where c.id = conversation_id and c.user_id = (select auth.uid())
  ));
