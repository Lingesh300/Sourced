-- Personal practice notes only. Clients cannot create coaching or credit events.
create or replace function public.save_practice_note(
  p_draft uuid, p_revision integer, p_card text, p_topic text, p_question text, p_answer text
) returns uuid language plpgsql security definer set search_path = '' as $$
declare
  saved_id uuid;
  owner_id uuid := auth.uid();
begin
  if owner_id is null or not exists (
    select 1 from public.resume_drafts
    where id = p_draft and user_id = owner_id and approved and revision = p_revision
  ) then raise exception 'Approved draft unavailable'; end if;
  if coalesce(length(trim(p_answer)),0) not between 1 and 1500
    or coalesce(length(p_question),0) not between 1 and 500
    or coalesce(length(p_topic),0) not between 1 and 100
    or coalesce(p_card,'') !~ '^(skill|line)-[0-9]{1,5}$'
  then raise exception 'Invalid note'; end if;
  perform pg_advisory_xact_lock(hashtextextended(owner_id::text,0));
  if (select count(*) from public.preparation_sessions where draft_id=p_draft) >= 100
    then raise exception 'Delete an older note first'; end if;
  insert into public.preparation_sessions(draft_id,draft_revision,kind,content)
    values (p_draft,p_revision,'defence',jsonb_build_object(
      'type','personal_note','card',p_card,'topic',p_topic,'question',p_question,'answer',p_answer))
    returning id into saved_id;
  return saved_id;
end $$;
revoke all on function public.save_practice_note(uuid,integer,text,text,text,text) from public,anon,authenticated;
grant execute on function public.save_practice_note(uuid,integer,text,text,text,text) to authenticated;

create or replace function public.review_balance()
returns bigint language sql stable security invoker set search_path = '' as $$
  select coalesce(sum(amount),0) from public.credit_events where user_id=(select auth.uid())
$$;
revoke all on function public.review_balance() from public,anon,authenticated;
grant execute on function public.review_balance() to authenticated;
