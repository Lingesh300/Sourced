insert into storage.buckets (id,name,public,file_size_limit,allowed_mime_types)
values ('certificates','certificates',false,10485760,array['application/pdf','image/jpeg','image/png']);

create policy certificate_read on storage.objects for select to authenticated
using (bucket_id='certificates' and (storage.foldername(name))[1]=(select auth.uid())::text);
create policy certificate_insert on storage.objects for insert to authenticated
with check (bucket_id='certificates' and (storage.foldername(name))[1]=(select auth.uid())::text
  and name ~ '^[0-9a-f-]{36}/[0-9a-f]{64}$');
create policy certificate_delete on storage.objects for delete to authenticated
using (bucket_id='certificates' and (storage.foldername(name))[1]=(select auth.uid())::text);

-- Store the file and its descriptive metadata together. A completed upload
-- becomes visible immediately without a second write or an orphaned catalog row.
create view public.documents with (security_invoker=true) as
select id, name as object_path, coalesce(user_metadata->>'filename','Certificate') as filename,
       metadata->>'mimetype' as mime_type, (metadata->>'size')::bigint as size_bytes,
       user_metadata->>'batch_id' as batch_id, created_at
from storage.objects
where bucket_id='certificates' and (storage.foldername(name))[1]=(select auth.uid())::text;
revoke all on public.documents from public, anon, authenticated;
grant select on public.documents to authenticated;

