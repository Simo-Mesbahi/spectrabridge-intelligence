-- Provider-neutral dedicated PostgreSQL migration. Run only on a NEW SpectraBridge database.
begin;
create role spectrabridge_api nologin nosuperuser nocreatedb nocreaterole nobypassrls;
create role spectrabridge_public_reader nologin nosuperuser nocreatedb nocreaterole nobypassrls;
create schema if not exists private;
create table private.app_users(
 id uuid primary key default gen_random_uuid(),
 identity_provider text not null,
 subject text not null,
 unique(identity_provider,subject)
);
-- A trusted server must verify identity and set this context in a transaction.
-- Never grant this role or an SQL connection to an untrusted browser.
create function private.current_user_id() returns uuid
language sql stable set search_path='' as $$
select nullif(current_setting('spectrabridge.user_id',true),'')::uuid
$$;
revoke all on function private.current_user_id() from public;
grant execute on function private.current_user_id() to spectrabridge_api;
revoke all on schema private from public;
grant usage on schema private to spectrabridge_api;
create table public.organizations(id uuid primary key default gen_random_uuid(), name text not null, created_at timestamptz not null default now());
create table public.memberships(org_id uuid references public.organizations(id), user_id uuid references private.app_users(id), role text not null check(role in ('owner','scientist','reviewer','viewer')), primary key(org_id,user_id));
create table public.laboratories(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),name text not null,unique(org_id,id));
create table public.instrument_models(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),manufacturer text not null,model text not null,technique text not null,unique(org_id,id));
create table public.instruments(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),laboratory_id uuid not null,model_id uuid not null,serial_number text,unique(org_id,id),foreign key(org_id,laboratory_id) references public.laboratories(org_id,id),foreign key(org_id,model_id) references public.instrument_models(org_id,id));
create table public.samples(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),laboratory_id uuid not null,external_id text not null,metadata jsonb not null default '{}',unique(org_id,id),unique(org_id,laboratory_id,external_id),foreign key(org_id,laboratory_id) references public.laboratories(org_id,id));
create table public.parser_versions(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),name text not null,version text not null,code_sha text not null,unique(org_id,id),unique(org_id,name,version));
create table public.schema_versions(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),version text not null,definition jsonb not null,unique(org_id,id),unique(org_id,version));
create table public.raw_files(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),sha256 text not null check(sha256 ~ '^[0-9a-f]{64}$'),file_name text not null,object_path text not null,bytes bigint not null check(bytes>0),source_url text,source_doi text,license text not null,acquired_at timestamptz not null,metadata jsonb not null default '{}',unique(org_id,id),unique(org_id,sha256),unique(org_id,object_path),check(object_path like org_id::text||'/%'));
create table public.import_jobs(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),raw_file_id uuid not null,parser_version_id uuid not null,status text not null check(status in('queued','running','accepted','quarantined','failed')),report jsonb not null default '{}',created_at timestamptz not null default now(),unique(org_id,id),unique(org_id,raw_file_id,parser_version_id),foreign key(org_id,raw_file_id) references public.raw_files(org_id,id),foreign key(org_id,parser_version_id) references public.parser_versions(org_id,id));
create table public.measurements(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),sample_id uuid not null,instrument_id uuid not null,raw_file_id uuid not null,parser_version_id uuid not null,schema_version_id uuid not null,ordinal integer not null default 0 check(ordinal>=0),technique text not null,acquired_at timestamptz,metadata jsonb not null default '{}',unique(org_id,id),unique(org_id,raw_file_id,parser_version_id,ordinal),foreign key(org_id,sample_id) references public.samples(org_id,id),foreign key(org_id,instrument_id) references public.instruments(org_id,id),foreign key(org_id,raw_file_id) references public.raw_files(org_id,id),foreign key(org_id,parser_version_id) references public.parser_versions(org_id,id),foreign key(org_id,schema_version_id) references public.schema_versions(org_id,id));
create table public.acquisition_settings(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),measurement_id uuid not null,settings jsonb not null,unique(org_id,id),unique(org_id,measurement_id),foreign key(org_id,measurement_id) references public.measurements(org_id,id));
create table public.spectral_arrays(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),measurement_id uuid not null,x_unit text not null,y_unit text not null,points integer not null check(points>=2),object_path text not null,sha256 text not null check(sha256 ~ '^[0-9a-f]{64}$'),unique(org_id,id),foreign key(org_id,measurement_id) references public.measurements(org_id,id),check(object_path like org_id::text||'/%'));
create table public.processing_methods(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),name text not null,version text not null,code_sha text not null,unique(org_id,id),unique(org_id,name,version));
create table public.processed_spectra(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),array_id uuid not null,method_id uuid not null,parent_id uuid,parameters jsonb not null,sha256 text not null check(sha256 ~ '^[0-9a-f]{64}$'),object_path text not null,created_at timestamptz not null default now(),unique(org_id,id),unique(org_id,sha256),foreign key(org_id,array_id) references public.spectral_arrays(org_id,id),foreign key(org_id,method_id) references public.processing_methods(org_id,id),foreign key(org_id,parent_id) references public.processed_spectra(org_id,id),check(object_path like org_id::text||'/%'));
create table public.reference_libraries(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),name text not null,source_url text not null,license text not null,version text not null,unique(org_id,id));
create table public.reference_spectra(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),library_id uuid not null,array_id uuid not null,reference_label text not null,unique(org_id,id),foreign key(org_id,library_id) references public.reference_libraries(org_id,id),foreign key(org_id,array_id) references public.spectral_arrays(org_id,id));
create table public.validation_results(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),measurement_id uuid not null,rule text not null,passed boolean not null,detail jsonb not null default '{}',unique(org_id,id),foreign key(org_id,measurement_id) references public.measurements(org_id,id));
create table public.scientific_reviews(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),processed_id uuid not null,reviewer_id uuid not null references private.app_users(id),decision text not null check(decision in('pending','accepted','rejected')),notes text not null,created_at timestamptz not null default now(),unique(org_id,id),foreign key(org_id,processed_id) references public.processed_spectra(org_id,id));
create table public.data_quality_issues(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),job_id uuid not null,severity text not null check(severity in('info','warning','error')),code text not null,detail jsonb not null,unique(org_id,id),foreign key(org_id,job_id) references public.import_jobs(org_id,id));
create table public.audit_logs(id uuid primary key default gen_random_uuid(),org_id uuid not null references public.organizations(id),actor_id uuid references private.app_users(id),event text not null,payload jsonb not null,created_at timestamptz not null default now(),unique(org_id,id));
-- Only a trusted database role provisions memberships. No self-assignment or escalation.
create function private.is_member(target uuid, roles text[] default null) returns boolean
language sql stable security definer set search_path='' as $$
select exists(select 1 from public.memberships m where m.org_id=target and m.user_id=(select private.current_user_id()) and (roles is null or m.role=any(roles)));
$$;
revoke all on function private.is_member(uuid,text[]) from public;
grant execute on function private.is_member(uuid,text[]) to spectrabridge_api;
-- Read policies for every organization-owned table; minimal grants; scientific artifacts append-only.
do $$
declare t text;
begin
foreach t in array array['organizations','memberships','laboratories','instrument_models','instruments','samples','parser_versions','schema_versions','raw_files','import_jobs','measurements','acquisition_settings','spectral_arrays','processing_methods','processed_spectra','reference_libraries','reference_spectra','validation_results','scientific_reviews','data_quality_issues','audit_logs'] loop
execute format('alter table public.%I enable row level security',t);
execute format('revoke all on table public.%I from public,spectrabridge_api',t);
execute format('grant select on table public.%I to spectrabridge_api',t);
if t='organizations' then
execute 'create policy org_read on public.organizations for select to spectrabridge_api using (private.is_member(id))';
elsif t='memberships' then
execute 'create policy membership_read on public.memberships for select to spectrabridge_api using (user_id=(select private.current_user_id()) or private.is_member(org_id,array[''owner'']))';
else
execute format('create index on public.%I(org_id)',t);
execute format('create policy tenant_read on public.%I for select to spectrabridge_api using (private.is_member(org_id))',t);
end if;
end loop;
foreach t in array array['laboratories','instrument_models','instruments','samples'] loop
execute format('grant insert,update on public.%I to spectrabridge_api',t);
execute format('create policy scientist_insert on public.%I for insert to spectrabridge_api with check (private.is_member(org_id,array[''owner'',''scientist'']))',t);
execute format('create policy scientist_update on public.%I for update to spectrabridge_api using (private.is_member(org_id,array[''owner'',''scientist''])) with check (private.is_member(org_id,array[''owner'',''scientist'']))',t);
end loop;
end $$;
grant insert on public.scientific_reviews to spectrabridge_api;
create policy review_insert on public.scientific_reviews for insert to spectrabridge_api with check(private.is_member(org_id,array['owner','reviewer']) and reviewer_id=(select private.current_user_id()));
create index on public.memberships(user_id,org_id);
create index on public.measurements(org_id,sample_id);
create index on public.import_jobs(org_id,status,created_at desc);
create index on public.processed_spectra(org_id,array_id);

-- Public CC BY research corpus is intentionally isolated from private laboratory data.
create schema research;
revoke all on schema research from public;
grant usage on schema research to spectrabridge_public_reader;
create table research.sources(
 doi text primary key, license text not null, archive_sha256 text not null check(archive_sha256 ~ '^[0-9a-f]{64}$'),
 provenance jsonb not null, axis double precision[] not null check(cardinality(axis)>=2),
 unique(doi,archive_sha256)
);
create table research.source_files(
 doi text not null references research.sources(doi), sha256 text not null check(sha256 ~ '^[0-9a-f]{64}$'),
 filename text not null, metadata jsonb not null, primary key(doi,sha256)
);
create table research.samples(
 doi text not null references research.sources(doi), id text not null, source_sha256 text not null,
 normalized_sha256 text not null check(normalized_sha256 ~ '^[0-9a-f]{64}$'), cereal text not null,
 country text not null, year int not null, metadata jsonb not null,
 primary key(doi,id), foreign key(doi,source_sha256) references research.source_files(doi,sha256)
);
create index research_samples_filter on research.samples(doi,cereal,country,year,id);
create table research.spectra(
 doi text not null, sample_id text not null, points int not null check(points>=2),
 reflectance double precision[] not null, primary key(doi,sample_id),
 foreign key(doi,sample_id) references research.samples(doi,id),
 check(cardinality(reflectance)=points)
);
create table research.analytics(
 doi text primary key references research.sources(doi), evidence jsonb not null
);
grant select on all tables in schema research to spectrabridge_public_reader;
commit;
