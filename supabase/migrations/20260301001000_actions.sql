-- Mutations are narrow RPCs. Caller identity always comes from the verified JWT.
create function public.record_activity(c uuid,activity text,subject uuid default null)
returns void language plpgsql security definer set search_path='' as $$
begin
 if not church_private.active(c) or activity not in ('search','view','download','chat') then raise insufficient_privilege; end if;
 insert into public.audit_logs(church_id,action,target) values(c,activity,subject);
end $$;

create function public.manage_member(c uuid,person uuid,state text,level text,teams jsonb)
returns void language plpgsql security definer set search_path='' as $$
begin
 if not church_private.active(c,true) or person=auth.uid() then raise insufficient_privilege; end if;
 update public.church_memberships set status=state,role=level where user_id=person and church_id=c;
 if not found then raise insufficient_privilege; end if;
 delete from public.department_memberships where church_id=c and user_id=person;
 insert into public.department_memberships(church_id,user_id,department_id,role)
 select c,person,key::uuid,value from jsonb_each_text(teams);
 insert into public.audit_logs(church_id,action,target) values(c,'member',person);
end $$;
create function public.manage_department(c uuid,label text,dept uuid default null)
returns void language plpgsql security definer set search_path='' as $$
begin
 if not church_private.active(c,true) then raise insufficient_privilege; end if;
 if dept is null then
 insert into public.departments(church_id,name) values(c,trim(label)) returning id into dept;
 else
 update public.departments set name=trim(label) where id=dept and church_id=c;
 if not found then raise insufficient_privilege; end if;
 end if;
 insert into public.audit_logs(church_id,action,target) values(c,'department',dept);
end $$;

create function public.save_document(c uuid,doc uuid,meta jsonb,parts jsonb default null,readers uuid[] default null)
returns uuid language plpgsql security definer set search_path='' as $$
declare
 old public.documents%rowtype;
 dep uuid;
 is_admin boolean:=church_private.active(c,true);
 creating boolean;
 folder text:=c::text||'/'||auth.uid()::text||'/'||doc::text;
begin
 if not church_private.active(c) then raise insufficient_privilege; end if;
 select * into old from public.documents where id=doc and church_id=c for update;
 creating:=not found;
 dep:=coalesce((meta->>'department_id')::uuid,old.department_id);
 if not is_admin and (not church_private.staff(dep) or readers is not null or
 coalesce(meta->>'visibility',old.visibility)='restricted' or
 (not creating and (old.visibility='restricted' or not church_private.staff(old.department_id)))) then
 raise insufficient_privilege;
 end if;
 if creating then
 if parts is null or not exists(select from storage.objects where bucket_id='church-originals' and name=folder) then
 raise insufficient_privilege; end if;
 insert into public.documents(id,church_id,department_id,document_type_id,title,document_date,
 file_name,mime_type,storage_path,uploaded_by)
 values(doc,c,dep,(meta->>'document_type_id')::uuid,meta->>'title',(meta->>'document_date')::date,
 meta->>'file_name',meta->>'mime_type',folder,auth.uid());
 end if;
 update public.documents set title=coalesce(meta->>'title',title),department_id=dep,
 document_type_id=coalesce((meta->>'document_type_id')::uuid,document_type_id),
 document_date=coalesce((meta->>'document_date')::date,document_date),
 description=coalesce(meta->>'description',description),
 event_key=coalesce(meta->>'event_key',event_key),
 keywords=case when meta ? 'keywords' then array(select jsonb_array_elements_text(meta->'keywords')) else keywords end,
 visibility=coalesce(meta->>'visibility',visibility),status=coalesce(meta->>'status',status),
 external_ai_allowed=coalesce((meta->>'external_ai_allowed')::boolean,external_ai_allowed),
 updated_at=clock_timestamp() where id=doc and church_id=c;
 if parts is not null then
 if jsonb_array_length(parts) not between 1 and 500 then raise exception 'invalid chunks'; end if;
 delete from public.document_chunks where document_id=doc;
 insert into public.document_chunks(document_id,chunk_index,content,page_number)
 select doc,i-1,p->>'content',(p->>'page_number')::integer from jsonb_array_elements(parts) with ordinality as t(p,i)
 where length(trim(p->>'content'))>0;
 if not found then raise exception 'empty text'; end if;
 end if;
 if readers is not null then
 delete from public.document_access_rules where document_id=doc;
 insert into public.document_access_rules(church_id,document_id,user_id) select c,doc,unnest(readers);
 end if;
 insert into public.audit_logs(church_id,action,target) values(c,case when creating then 'create' else 'edit' end,doc);
 return doc;
end $$;
revoke execute on function public.save_document,public.manage_member,public.manage_department,public.record_activity from public,anon;
grant execute on function public.save_document,public.manage_member,public.manage_department,public.record_activity to authenticated;
grant insert(church_id) on chat_sessions to authenticated;
grant insert(session_id,question,answer,mode,status,search_type,sources,clarification_question) on chat_messages to authenticated;
create policy start_session on chat_sessions for insert to authenticated with check(user_id=auth.uid() and church_private.active(church_id));
create policy post_turn on chat_messages for insert to authenticated with check(exists(select from chat_sessions s where s.id=session_id));
