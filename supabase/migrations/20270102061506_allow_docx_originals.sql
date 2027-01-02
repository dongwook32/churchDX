-- Keep the same private bucket, size limit, storage paths and RLS policies.
alter table public.documents
  drop constraint documents_mime_type_check,
  add constraint documents_mime_type_check check (mime_type in (
    'application/pdf', 'text/plain',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
  ));

do $$
declare
  word_mime constant text := 'application/vnd.openxmlformats-officedocument.wordprocessingml.document';
begin
  update storage.buckets
     set allowed_mime_types = case when word_mime = any(allowed_mime_types)
         then allowed_mime_types else array_append(allowed_mime_types, word_mime) end
   where id = 'church-originals' and not public and allowed_mime_types is not null;
  if not found then
    raise exception 'Expected private church-originals bucket with MIME restrictions';
  end if;
end $$;
