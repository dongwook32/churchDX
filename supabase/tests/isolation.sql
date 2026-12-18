-- Execute with psql after seed. No persistent changes.
begin;
do $$
declare c uuid; other uuid; bad_dept uuid;
begin
 select church_id into c from public.church_memberships m join public.profiles p on m.user_id=p.id where p.email='member@example.test';
 select id,church_id into bad_dept,other from public.departments where church_id<>c limit 1;
 assert other is not null;
 begin
  update public.documents set department_id=bad_dept where church_id=c;
  raise exception 'cross-church department accepted';
 exception when foreign_key_violation then null;
 end;
end $$;
select set_config('request.jwt.claim.sub',(select id::text from public.profiles where email='member@example.test'),true);
set local role authenticated;
do $$
begin
 assert (select count(*) from public.churches)=1;
 assert not exists(select from public.documents where status<>'published' or title like '%관리자 전용%' or title like '%테스트교회%');
 assert not exists(select from public.document_chunks where content like '%달빛호수%' or content like '%은하정원%');
 assert (select count(*) from public.documents where title like '2026년 3월 % 주보')=5;
 assert not has_table_privilege('authenticated','public.church_memberships','UPDATE');
end $$;
rollback;
