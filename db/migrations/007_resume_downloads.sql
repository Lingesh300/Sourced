create table public.resume_downloads (
  id bigint generated always as identity primary key,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  draft_id uuid not null,
  revision integer not null,
  title text not null,
  certificate_count bigint not null,
  project_count bigint not null,
  created_at timestamptz not null default now()
);
create index resume_downloads_owner_history on public.resume_downloads(user_id,id desc);
alter table public.resume_downloads enable row level security;
create policy read_downloads on public.resume_downloads for select to authenticated
using (user_id=(select auth.uid()));
create policy add_download on public.resume_downloads for insert to authenticated
with check (user_id=(select auth.uid()));
revoke all on public.resume_downloads from public,anon,authenticated;
grant select, insert(draft_id,revision) on public.resume_downloads to authenticated;

create function public.snapshot_resume_download() returns trigger
language plpgsql security invoker set search_path='' as $$
begin
  select d.title into new.title from public.resume_drafts d
  where d.id=new.draft_id and d.user_id=auth.uid() and d.approved and d.revision=new.revision;
  if not found then
    raise exception using errcode='PT409', message='The draft changed. Reload before downloading.';
  end if;
  select count(*) into new.certificate_count from public.documents;
  select count(*) into new.project_count from public.projects
  where user_id=auth.uid() and source_type='document';
  return new;
end $$;
revoke all on function public.snapshot_resume_download() from public,anon,authenticated;
create trigger snapshot_resume_download before insert on public.resume_downloads
for each row execute function public.snapshot_resume_download();
