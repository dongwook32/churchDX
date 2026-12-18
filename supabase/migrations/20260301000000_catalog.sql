create extension if not exists vector with schema extensions;
create extension if not exists pg_trgm with schema extensions;
create schema church_private;
set search_path=public,extensions;

create table churches(id uuid primary key default gen_random_uuid(), name text not null);
create table profiles(id uuid primary key references auth.users on delete cascade, name text not null, email text not null unique);
create table church_memberships(
 church_id uuid references churches on delete cascade, user_id uuid references profiles on delete cascade unique,
 role text not null check(role in ('member','admin')),
 status text not null check(status in ('pending','approved','disabled')),
 primary key(church_id,user_id));
create table departments(
 id uuid primary key default gen_random_uuid(), church_id uuid not null references churches on delete cascade,
 name text not null check(length(trim(name)) between 1 and 40), unique(church_id,name),unique(church_id,id));
create table department_memberships(
 church_id uuid not null, department_id uuid, user_id uuid,
 role text not null check(role in ('staff','member')), primary key(department_id,user_id),
 foreign key(church_id,user_id) references church_memberships on delete cascade,
 foreign key(church_id,department_id) references departments(church_id,id) on delete cascade);
create table document_types(
 id uuid primary key default gen_random_uuid(), church_id uuid not null references churches on delete cascade,
 name text not null, unique(church_id,name),unique(church_id,id));
create table documents(
 id uuid primary key default gen_random_uuid(),church_id uuid not null references churches on delete cascade,
 department_id uuid not null,document_type_id uuid not null,title text not null check(length(trim(title)) between 1 and 160),
 description text not null default '', document_date date not null,event_key text,
 file_name text not null, storage_path text not null unique, mime_type text not null check(mime_type in ('application/pdf','text/plain')),
 visibility text not null default 'department' check(visibility in ('church','department','restricted')),
 external_ai_allowed boolean not null default false,
 status text not null default 'draft' check(status in ('draft','reviewing','published','archived')),
 keywords text[] not null default '{}',uploaded_by uuid not null,
 created_at timestamptz not null default now(),updated_at timestamptz not null default now(),
 unique(church_id,id),
 foreign key(church_id,department_id) references departments(church_id,id),
 foreign key(church_id,document_type_id) references document_types(church_id,id),
 foreign key(church_id,uploaded_by) references church_memberships);
create table document_chunks(
 id uuid primary key default gen_random_uuid(), document_id uuid not null references documents on delete cascade,
 chunk_index integer not null check(chunk_index>=0),page_number integer check(page_number>0),
 content text not null,embedding vector(1536),created_at timestamptz not null default now(),unique(document_id,chunk_index));
create table document_access_rules(
 church_id uuid not null,document_id uuid,user_id uuid,primary key(document_id,user_id),
 foreign key(church_id,document_id) references documents(church_id,id) on delete cascade,
 foreign key(church_id,user_id) references church_memberships on delete cascade);
create table chat_sessions(
 id uuid primary key default gen_random_uuid(),church_id uuid not null,user_id uuid not null default auth.uid(),
 created_at timestamptz not null default now(),foreign key(church_id,user_id) references church_memberships on delete cascade);
-- 한 행은 한 턴. 대화 제목과 출처 원문을 별도 캐시에 복제하지 않는다.
create table chat_messages(
 id uuid primary key default gen_random_uuid(),session_id uuid not null references chat_sessions on delete cascade,
 question text not null,answer text not null,search_type text not null,mode text not null,status text not null,
 clarification_question text, sources uuid[] not null,created_at timestamptz not null default now());
create table audit_logs(id bigint generated always as identity primary key,
 church_id uuid not null references churches on delete cascade,user_id uuid not null default auth.uid(),
 action text not null,target uuid,created_at timestamptz not null default now());
create index on documents(church_id,status,document_date desc);
create index on documents(department_id);
create index on documents using gin(title gin_trgm_ops);
create index on document_chunks using gin(content gin_trgm_ops);
create index on document_chunks using hnsw(embedding vector_cosine_ops) where embedding is not null;
create index on chat_messages(session_id,created_at);
create index on audit_logs(church_id,created_at desc);
create index on department_memberships(user_id);

create function church_private.active(c uuid,admin_only boolean default false) returns boolean
language sql stable security definer set search_path='' as $$
 select exists(select from public.church_memberships where church_id=c and user_id=auth.uid()
 and status='approved' and (not admin_only or role='admin'))
$$;
create function church_private.staff(d uuid) returns boolean
language sql stable security definer set search_path='' as $$
 select exists(select from public.department_memberships where department_id=d and user_id=auth.uid() and role='staff'
 and church_private.active(church_id))
$$;
do $$
declare t text;
begin
 foreach t in array array['churches','profiles','church_memberships','departments','department_memberships',
 'document_types','documents','document_chunks','document_access_rules','chat_sessions','chat_messages','audit_logs'] loop
 execute format('alter table %I enable row level security', t);
 execute format('revoke all on %I from public, anon, authenticated',t);
 execute format('grant select on %I to authenticated',t);
 execute format('grant all on %I to service_role',t);
 end loop;
end $$;
grant usage on schema church_private to authenticated;
revoke all on all functions in schema church_private from public;
grant execute on all functions in schema church_private to authenticated;
create policy church_read on churches for select using(church_private.active(id));
create policy own_membership on church_memberships for select using(user_id=auth.uid() or church_private.active(church_id,true));
create policy person on profiles for select using(exists(select from church_memberships m where m.user_id=profiles.id and church_private.active(m.church_id)));
create policy dept on departments for select using(church_private.active(church_id));
create policy dept_role on department_memberships for select using(church_private.active(church_id) and (user_id=auth.uid() or church_private.active(church_id,true)));
create policy types on document_types for select using(church_private.active(church_id));
create policy access_list on document_access_rules for select using(church_private.active(church_id) and (user_id=auth.uid() or church_private.active(church_id,true)));
create policy doc on documents for select using(
 church_private.active(church_id) and (
 church_private.active(church_id,true) or
 (visibility!='restricted' and church_private.staff(department_id)) or
 (status='published' and (visibility='church' or
 (visibility='department' and exists(select from department_memberships m where m.department_id=documents.department_id and m.user_id=auth.uid())) or
 exists(select from document_access_rules r where r.document_id=documents.id and r.user_id=auth.uid())))));
create policy parts on document_chunks for select using(exists(select from documents d where d.id=document_chunks.document_id));
create policy history on chat_sessions for select using(user_id=auth.uid() and church_private.active(church_id));
create policy turns on chat_messages for select using(exists(select from chat_sessions s where s.id=chat_messages.session_id)
 and not exists(select from unnest(sources) x where not exists(
 select from document_chunks k join documents d on d.id=k.document_id where k.id=x and d.status='published' and d.updated_at<=chat_messages.created_at)));
create policy audit on audit_logs for select using(church_private.active(church_id,true));

insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('church-originals','church-originals',false,10485760,array['text/plain','application/pdf']);
create policy church_original_read on storage.objects for select to authenticated using(
 bucket_id='church-originals' and exists(select from public.documents d where d.storage_path=storage.objects.name));
-- Uploads go through FastAPI's validated storage adapter only.
create function public.search_documents(c uuid,q text default '',dept uuid default null,kind uuid default null,
 since date default null,until_date date default null,manage boolean default false)
returns setof public.documents language sql stable security invoker set search_path=public,extensions as $$
 select d.* from documents d where d.church_id=c and (d.status='published' or (manage and
 (church_private.active(c,true) or (d.visibility!='restricted' and church_private.staff(d.department_id)))))
 and (dept is null or d.department_id=dept) and (kind is null or d.document_type_id=kind)
 and (since is null or d.document_date>=since) and (until_date is null or d.document_date<=until_date)
 and (q='' or d.title ilike '%'||q||'%' or exists(select from document_chunks k where k.document_id=d.id and k.content ilike '%'||q||'%'))
 order by d.document_date desc,d.id
$$;
create function public.semantic_search(c uuid, query_vector vector(1536)) returns table(chunk_id uuid,score float)
language sql stable security invoker set search_path=public,extensions as $$
 select k.id,1-(k.embedding <=> query_vector) from document_chunks k join documents d on d.id=k.document_id
 where d.church_id=c and d.status='published' and d.external_ai_allowed and k.embedding is not null
 order by k.embedding <=> query_vector limit 10
$$;
revoke execute on function search_documents,semantic_search from public,anon;
grant execute on function search_documents,semantic_search to authenticated;
