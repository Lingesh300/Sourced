create table public.certificate_reviews (
  document_id uuid primary key references storage.objects(id) on delete cascade,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  state text not null check (state in ('processing','needs_review','ready','confirmed','failed')),
  category text check (category in ('Achievement','Course completion','Participation')),
  method text check (method in ('Text','OCR','Text + OCR')),
  reason text not null default '',
  excerpt text not null default '',
  lease uuid,
  started_at timestamptz not null default now(),
  check (state not in ('ready','confirmed') or category is not null)
);
create index certificate_reviews_user on public.certificate_reviews(user_id);
alter table public.certificate_reviews enable row level security;
create policy own_review on public.certificate_reviews for all to authenticated
using (user_id=(select auth.uid()))
with check (user_id=(select auth.uid()) and exists (
  select 1 from storage.objects o where o.id=document_id and o.bucket_id='certificates'
  and split_part(o.name,'/',1)=(select auth.uid())::text
));
revoke all on public.certificate_reviews from public, anon, authenticated;
grant select, insert, update on public.certificate_reviews to authenticated;

create function public.claim_certificate(doc uuid, ticket uuid, retry_failed boolean default false)
returns boolean language plpgsql security invoker set search_path='' as $$
begin
  insert into public.certificate_reviews(document_id,state,lease) values(doc,'processing',ticket)
  on conflict(document_id) do update set state='processing',lease=ticket,started_at=now(),reason=''
  where (certificate_reviews.state='processing' and certificate_reviews.started_at<now()-interval '5 minutes')
     or (retry_failed and certificate_reviews.state='failed');
  return found;
end $$;
create function public.confirm_certificates(docs uuid[]) returns integer
language plpgsql security invoker set search_path='' as $$
declare changed integer;
begin
  update public.certificate_reviews set state='confirmed' where document_id=any(docs)
    and user_id=auth.uid() and state='ready';
  get diagnostics changed=row_count;
  return changed;
end $$;
revoke all on function public.claim_certificate(uuid,uuid,boolean), public.confirm_certificates(uuid[]) from public, anon;
grant execute on function public.claim_certificate(uuid,uuid,boolean), public.confirm_certificates(uuid[]) to authenticated;

create or replace view public.documents with (security_invoker=true) as
select o.id, o.name as object_path, coalesce(o.user_metadata->>'filename','Certificate') as filename,
       o.metadata->>'mimetype' as mime_type, (o.metadata->>'size')::bigint as size_bytes,
       o.user_metadata->>'batch_id' as batch_id, o.created_at,
       coalesce(r.state,'queued') as state, r.category, r.method, r.reason, r.excerpt, r.started_at
from storage.objects o left join public.certificate_reviews r on r.document_id=o.id
where o.bucket_id='certificates' and split_part(o.name,'/',1)=(select auth.uid())::text;

