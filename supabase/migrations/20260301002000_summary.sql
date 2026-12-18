-- Allow the actual authenticated GET only. A reader cannot issue a transferable signed URL.
alter policy church_original_read on storage.objects using (
 bucket_id='church-originals' and storage.allow_only_operation('object.get_authenticated')
 and exists(select from public.documents d where d.storage_path=storage.objects.name)
);
create function public.document_overview(c uuid) returns jsonb
language sql stable security invoker set search_path='' as $$
 with visible as (
  select * from public.documents where church_id=c and status='published'
 )
 select jsonb_build_object(
 'total',(select count(*) from visible),
 'counts',coalesce((select jsonb_object_agg(document_type_id,n)
   from (select document_type_id,count(*) n from visible group by document_type_id) t),'{}'::jsonb),
 'items',coalesce((select jsonb_agg(t order by created_at desc)
   from (select id,title,department_id,document_type_id,document_date,status,created_at
         from visible order by created_at desc limit 6) t),'[]'::jsonb))
$$;
revoke execute on function public.document_overview from public,anon;
grant execute on function public.document_overview to authenticated;
