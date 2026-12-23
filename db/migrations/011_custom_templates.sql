-- Apply after 009. Keep the existing owner-only policy.
begin;
alter table public.resume_preferences
  drop constraint resume_preferences_template_key_check,
  add constraint resume_preferences_template_key_check check (
    template_key in ('classic','harvard','campus','developer','minimal','graduate',
                     'executive','research','modern','project-first')
    or template_key ~ '^ref1_[01](1[6-9]|2[0-4])[ldbn]_[a-f0-9]{6}_[0-4]{2,5}$'
  );
commit;
