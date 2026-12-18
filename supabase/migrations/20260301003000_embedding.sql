-- Never reuse vectors after permission, body or model changes.
alter table public.document_chunks add column embedding_model text;
create function church_private.clear_embeddings() returns trigger language plpgsql
security definer set search_path='' as $$
begin
 if not new.external_ai_allowed then
 update public.document_chunks set embedding=null,embedding_model=null where document_id=new.id and embedding is not null;
 end if;
 return new;
end $$;
create trigger revoke_embedding after update of external_ai_allowed on public.documents
for each row execute function church_private.clear_embeddings();

-- Only legitimately indexed rows from the configured 1536-dimensional model participate.
create or replace function public.semantic_search(c uuid,query_vector extensions.vector(1536))
returns table(chunk_id uuid,score float) language sql stable security invoker set search_path=public,extensions as $$
 select k.id,1-(k.embedding <=> query_vector) from document_chunks k join documents d on d.id=k.document_id
 where d.church_id=c and d.status='published' and d.external_ai_allowed and k.embedding is not null
 and k.embedding_model='text-embedding-3-small'
 order by k.embedding <=> query_vector limit 10
$$;
create function public.index_chunk(c uuid,part uuid,vec extensions.vector(1536)) returns void
language plpgsql security definer set search_path='' as $$
begin
 if not church_private.active(c,true) then raise insufficient_privilege; end if;
 update public.document_chunks k set embedding=vec,embedding_model='text-embedding-3-small'
 from public.documents d where d.church_id=c and d.id=k.document_id and k.id=part
 and d.status='published' and d.external_ai_allowed;
 if not found then raise insufficient_privilege; end if;
 insert into public.audit_logs(church_id,action,target) values(c,'index',part);
end $$;
revoke execute on function public.index_chunk from public,anon;
grant execute on function public.index_chunk to authenticated;
