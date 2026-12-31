-- Run against a disposable dedicated PostgreSQL database; rolls back.
begin;
insert into private.app_users(id,identity_provider,subject) values('10000000-0000-0000-0000-000000000001','test','alice'),('10000000-0000-0000-0000-000000000002','test','bob');
insert into public.organizations(id,name) values('20000000-0000-0000-0000-000000000001','A'),('20000000-0000-0000-0000-000000000002','B');
insert into public.memberships values('20000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','scientist'),('20000000-0000-0000-0000-000000000002','10000000-0000-0000-0000-000000000002','viewer');
insert into public.laboratories(id,org_id,name) values('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','A lab'),('30000000-0000-0000-0000-000000000002','20000000-0000-0000-0000-000000000002','B lab');
set local role spectrabridge_api;
select set_config('spectrabridge.user_id','10000000-0000-0000-0000-000000000001',true);
do $$begin
if (select count(*) from public.laboratories)<>1 then raise exception 'Tenant isolation failed';end if;
if exists(select 1 from public.laboratories where name='B lab') then raise exception 'Other tenant visible';end if;
begin insert into public.laboratories(org_id,name) values('20000000-0000-0000-0000-000000000002','attack');raise exception 'Unexpected cross-tenant insert';exception when insufficient_privilege then null;end;
begin insert into public.memberships values('20000000-0000-0000-0000-000000000002','10000000-0000-0000-0000-000000000001','owner');raise exception 'Unexpected privilege escalation';exception when insufficient_privilege then null;end;
begin insert into public.samples(org_id,laboratory_id,external_id) values('20000000-0000-0000-0000-000000000001','30000000-0000-0000-0000-000000000002','cross');raise exception 'Unexpected cross-tenant FK';exception when foreign_key_violation then null;end;
end$$;
select set_config('spectrabridge.user_id','10000000-0000-0000-0000-000000000002',true);
do $$begin
if (select count(*) from public.laboratories)<>1 then raise exception 'Viewer isolation failed';end if;
begin insert into public.laboratories(org_id,name) values('20000000-0000-0000-0000-000000000002','attack');raise exception 'Unexpected viewer insert';exception when insufficient_privilege then null;end;
end$$;
select set_config('spectrabridge.user_id','',true);
do $$begin
if (select count(*) from public.laboratories)<>0 then raise exception 'Missing identity did not fail closed';end if;
end$$;
reset role;
set local role spectrabridge_public_reader;
do $$begin
perform count(*) from research.sources;
begin perform count(*) from public.laboratories;raise exception 'Public reader could access private data';exception when insufficient_privilege then null;end;
begin insert into research.sources(doi,license,archive_sha256,provenance,axis) values('test','test',repeat('a',64),'{}',array[1.0,2.0]);raise exception 'Public write allowed';exception when insufficient_privilege then null;end;
end$$;
reset role;
rollback;
