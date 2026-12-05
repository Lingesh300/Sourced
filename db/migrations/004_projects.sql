insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('project-files','project-files',false,10485760,array['application/pdf','application/vnd.openxmlformats-officedocument.wordprocessingml.document']);
create policy project_file_read on storage.objects for select to authenticated
using(bucket_id='project-files' and (storage.foldername(name))[1]=(select auth.uid())::text);
create policy project_file_add on storage.objects for insert to authenticated
with check(bucket_id='project-files' and (storage.foldername(name))[1]=(select auth.uid())::text and name ~ '^[0-9a-f-]{36}/[0-9a-f]{64}$');
create policy project_file_delete on storage.objects for delete to authenticated
using(bucket_id='project-files' and (storage.foldername(name))[1]=(select auth.uid())::text);

create table public.projects(
 id uuid primary key default gen_random_uuid(),
 user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
 source_type text not null check(source_type in ('document','github')),
 source_key text not null,
 source_name text not null,
 source_excerpt text not null,
 extracted jsonb not null,
 details jsonb not null,
 tier text not null default 'Normal' check(tier in ('Feature it','Normal','Only if there is space')),
 state text not null default 'proposal' check(state in ('proposal','confirmed')),
 created_at timestamptz not null default now(),
 unique(user_id,source_type,source_key),
 check((source_type='document' and source_key ~ '^[0-9a-f]{64}$') or
       (source_type='github' and source_key ~ '^[a-z0-9-]+/[a-z0-9._-]+$'))
);
alter table public.projects enable row level security;
create policy project_owner on public.projects for all to authenticated using(user_id=(select auth.uid())) with check(user_id=(select auth.uid()));
revoke all on public.projects from public,anon,authenticated;
grant select on public.projects to authenticated;
grant insert(source_type,source_key,source_name,source_excerpt,extracted,details) on public.projects to authenticated;
grant update(details,tier,state) on public.projects to authenticated;

