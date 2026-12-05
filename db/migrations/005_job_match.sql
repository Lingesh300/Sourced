create table public.jobs (
 id uuid primary key default gen_random_uuid(), user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
 description text not null, fingerprint text not null, requirements jsonb not null, analysis_mode text not null,
 title text not null, kept jsonb not null default '[]', revision integer not null default 0,
 created_at timestamptz not null default now(), unique(user_id,fingerprint)
);
alter table public.jobs enable row level security;
create policy job_owner on public.jobs for all to authenticated using(user_id=(select auth.uid())) with check(user_id=(select auth.uid()));
revoke all on public.jobs from public,anon,authenticated;
grant select on public.jobs to authenticated;
grant insert(description,fingerprint,requirements,analysis_mode,title) on public.jobs to authenticated;
grant update(kept,revision) on public.jobs to authenticated;
create table public.job_model_usage(user_id uuid not null references auth.users(id) on delete cascade, used_on date not null, calls integer not null, primary key(user_id,used_on));
alter table public.job_model_usage enable row level security;
revoke all on public.job_model_usage from public,anon,authenticated;
create function public.reserve_job_model_call() returns boolean language plpgsql security definer set search_path='' as $$
begin
 if auth.uid() is null then return false; end if;
 insert into public.job_model_usage values(auth.uid(),(now() at time zone 'UTC')::date,1)
 on conflict(user_id,used_on) do update set calls=job_model_usage.calls+1 where job_model_usage.calls<10;
 return found;
end $$;
revoke all on function public.reserve_job_model_call() from public, anon;
grant execute on function public.reserve_job_model_call() to authenticated;
