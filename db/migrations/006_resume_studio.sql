create table public.resume_drafts (
 id uuid primary key default gen_random_uuid(),
 user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
 job_id uuid not null references public.jobs(id) on delete cascade,
 selection_key text not null,
 title text not null,
 lines jsonb not null default '[]',
 candidate text not null default '',
 contact text not null default '',
 approved boolean not null default false,
 revision integer not null default 0,
 created_at timestamptz not null default now(),
 unique(user_id, job_id, selection_key)
);
alter table public.resume_drafts enable row level security;
create policy draft_owner on public.resume_drafts for all to authenticated
using(user_id=(select auth.uid())) with check(user_id=(select auth.uid()) and exists(
 select 1 from public.jobs j where j.id=job_id and j.user_id=(select auth.uid())
));
revoke all on public.resume_drafts from public, anon, authenticated;
grant select on public.resume_drafts to authenticated;
grant insert(job_id,selection_key,title,lines) on public.resume_drafts to authenticated;
grant update(lines,candidate,contact,approved,revision) on public.resume_drafts to authenticated;

