alter table public.certificate_reviews drop constraint certificate_reviews_category_check,
  add constraint certificate_reviews_category_check check (category in ('Achievement','Course completion','Participation','Experience'));
