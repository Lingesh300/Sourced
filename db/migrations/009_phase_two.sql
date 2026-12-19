-- Template selection belongs to the draft owner.
begin;

create table public.resume_preferences (
  draft_id uuid primary key references public.resume_drafts(id) on delete cascade,
  template_key text not null check (template_key in (
    'classic','harvard','campus','developer','minimal','graduate',
    'executive','research','modern','project-first'
  ))
);
alter table public.resume_preferences enable row level security;
revoke all on public.resume_preferences from public, anon, authenticated;
grant select, insert, update, delete on public.resume_preferences to authenticated;
create policy own_template on public.resume_preferences for all to authenticated
  using (exists (select 1 from public.resume_drafts d
    where d.id = draft_id and d.user_id = (select auth.uid())))
  with check (exists (select 1 from public.resume_drafts d
    where d.id = draft_id and d.user_id = (select auth.uid())));

commit;
