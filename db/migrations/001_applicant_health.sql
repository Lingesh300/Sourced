create function public.applicant_health() returns boolean
language sql stable security invoker set search_path = ''
as $$ select true $$;
revoke all on function public.applicant_health() from public;
grant execute on function public.applicant_health() to anon, authenticated;

