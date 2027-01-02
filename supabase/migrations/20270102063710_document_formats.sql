-- Preserve private access and the bucket size limit. Only authorized readers
-- can fetch object metadata and content; listing and signing remain denied.
alter table public.documents
  drop constraint documents_mime_type_check,
  add constraint documents_mime_type_check check (mime_type in (
    'application/pdf',
    'text/plain',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/msword',
    'application/x-hwp',
    'application/hwp+zip',
    'application/vnd.oasis.opendocument.text',
    'application/vnd.oasis.opendocument.spreadsheet',
    'application/vnd.oasis.opendocument.presentation',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    'application/vnd.ms-excel',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'application/rtf',
    'text/csv',
    'text/tab-separated-values',
    'text/markdown'
  ));

do $$
begin
  update storage.buckets set allowed_mime_types = array[
    'application/pdf',
    'text/plain',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/msword',
    'application/x-hwp',
    'application/hwp+zip',
    'application/vnd.oasis.opendocument.text',
    'application/vnd.oasis.opendocument.spreadsheet',
    'application/vnd.oasis.opendocument.presentation',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    'application/vnd.ms-excel',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'application/rtf',
    'text/csv',
    'text/tab-separated-values',
    'text/markdown'
  ]::text[] where id='church-originals' and not public;
  if not found then raise exception 'Private original bucket expected'; end if;
end $$;

alter policy church_original_read on storage.objects using (
  bucket_id='church-originals'
  and (storage.allow_only_operation('object.get_authenticated')
       or storage.allow_only_operation('object.get_authenticated_info'))
  and exists(select from public.documents d where d.storage_path=storage.objects.name)
);
