-- Day 1 foundation. Only trusted services can grant credits or store coaching output.
begin;

create table public.resume_preferences (
  draft_id uuid primary key references public.resume_drafts(id) on delete cascade,
  template_key text not null check (template_key ~ '^[a-z][a-z0-9_-]{0,63}$')
);
alter table public.resume_preferences enable row level security;
revoke all on public.resume_preferences from public, anon, authenticated;
grant select, insert, update, delete on public.resume_preferences to authenticated;
create policy own_template on public.resume_preferences for all to authenticated
  using (exists (select 1 from public.resume_drafts d
    where d.id = draft_id and d.user_id = (select auth.uid())))
  with check (exists (select 1 from public.resume_drafts d
    where d.id = draft_id and d.user_id = (select auth.uid())));

create table public.preparation_sessions (
  id uuid primary key default gen_random_uuid(),
  draft_id uuid not null references public.resume_drafts(id) on delete cascade,
  draft_revision integer not null check (draft_revision >= 0),
  kind text not null check (kind in ('defence', 'mock_interview')),
  content jsonb not null check (jsonb_typeof(content) = 'object'),
  created_at timestamptz not null default now()
);
create index preparation_by_draft on public.preparation_sessions(draft_id, created_at desc);
alter table public.preparation_sessions enable row level security;
revoke all on public.preparation_sessions from public, anon, authenticated;
grant select, delete on public.preparation_sessions to authenticated;
grant select, insert, update, delete on public.preparation_sessions to service_role;
create policy own_preparation on public.preparation_sessions for all to authenticated
  using (exists (select 1 from public.resume_drafts d
    where d.id = draft_id and d.user_id = (select auth.uid())))
  with check (false);

create table public.credit_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  event_key text not null unique check (length(event_key) between 1 and 200),
  kind text not null check (kind in ('trial','purchase','usage','refund','reversal')),
  amount integer not null check (
    (kind in ('trial','purchase','reversal') and amount > 0) or
    (kind in ('usage','refund') and amount < 0)
  ),
  created_at timestamptz not null default now()
);
create index credit_events_by_owner on public.credit_events(user_id, created_at desc);
alter table public.credit_events enable row level security;
revoke all on public.credit_events from public, anon, authenticated, service_role;
grant select (id,user_id,kind,amount,created_at) on public.credit_events to authenticated;
grant select, insert on public.credit_events to service_role;
create policy own_credit_history on public.credit_events for select to authenticated
  using (user_id = (select auth.uid()));

commit;
