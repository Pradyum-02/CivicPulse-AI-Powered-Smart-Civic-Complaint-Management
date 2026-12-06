create schema civicpulse_demo;
revoke all on schema civicpulse_demo from public, anon, authenticated;
create table civicpulse_demo.departments (
 id uuid primary key default gen_random_uuid(), code text unique not null, name text not null, active boolean not null default true
);
create table civicpulse_demo.wards (
 id uuid primary key default gen_random_uuid(), code text unique not null, name text not null, boundary extensions.geometry(MultiPolygon,4326)
);
create table civicpulse_demo.users (
 id uuid primary key default gen_random_uuid(), role text not null check(role in ('citizen','worker','admin')), name text not null,
 phone text unique, login_id text unique, password_hash text, department_id uuid references civicpulse_demo.departments(id), ward_id uuid references civicpulse_demo.wards(id),
 active boolean not null default true, capacity integer not null default 5 check(capacity>0), is_demo boolean not null default false, created_at timestamptz not null default now()
);
create table civicpulse_demo.categories (
 id uuid primary key default gen_random_uuid(), code text unique not null, name text not null, department_id uuid not null references civicpulse_demo.departments(id), sla_hours integer not null check(sla_hours>0)
);
create table civicpulse_demo.reports (
 id uuid primary key default gen_random_uuid(), tracking_code text unique not null default ('CP-'||upper(replace(gen_random_uuid()::text,'-',''))),
 citizen_id uuid not null references civicpulse_demo.users(id), category_id uuid not null references civicpulse_demo.categories(id),
 department_id uuid not null references civicpulse_demo.departments(id), ward_id uuid references civicpulse_demo.wards(id),
 assigned_worker_id uuid references civicpulse_demo.users(id), duplicate_of uuid references civicpulse_demo.reports(id),
 title text not null, description text not null default '', latitude double precision not null check(latitude between -90 and 90), longitude double precision not null check(longitude between -180 and 180),
 location extensions.geography(Point,4326) generated always as (extensions.st_setsrid(extensions.st_makepoint(longitude,latitude),4326)::extensions.geography) stored,
 address text, status text not null default 'submitted' check(status in ('submitted','assigned','in_progress','pending_approval','pending_confirmation','resolved','reopened','rejected','cancelled')),
 priority text not null default 'medium' check(priority in ('low','medium','high','critical')), priority_reason text, due_at timestamptz not null,
 is_demo boolean not null default false, created_at timestamptz not null default now(), updated_at timestamptz not null default now(), resolved_at timestamptz,
 check(duplicate_of is distinct from id)
);
create table civicpulse_demo.report_media (
 id uuid primary key default gen_random_uuid(), report_id uuid not null references civicpulse_demo.reports(id) on delete cascade, uploaded_by uuid not null references civicpulse_demo.users(id),
 kind text not null check(kind in ('before','after')), bucket text not null default 'complaint-images', object_path text unique not null check(object_path like 'civicpulse-demo/%'),
 sha256 text, mime_type text, latitude double precision check(latitude between -90 and 90), longitude double precision check(longitude between -180 and 180), created_at timestamptz not null default now()
);
create table civicpulse_demo.report_status_history (
 id bigint generated always as identity primary key, report_id uuid not null references civicpulse_demo.reports(id) on delete cascade,
 actor_id uuid references civicpulse_demo.users(id), old_status text, new_status text not null, note text, created_at timestamptz not null default now()
);
create table civicpulse_demo.assignments (
 id uuid primary key default gen_random_uuid(), report_id uuid not null references civicpulse_demo.reports(id) on delete cascade, worker_id uuid not null references civicpulse_demo.users(id), assigned_by uuid references civicpulse_demo.users(id), assigned_at timestamptz not null default now(), ended_at timestamptz
);
create unique index demo_one_active_assignment on civicpulse_demo.assignments(report_id) where ended_at is null;
create table civicpulse_demo.ai_assessments (
 id uuid primary key default gen_random_uuid(), report_id uuid not null references civicpulse_demo.reports(id) on delete cascade,
 model_name text not null, assessment_type text not null check(assessment_type in ('intake','duplicate','resolution','priority')), predicted_label text, confidence double precision check(confidence between 0 and 1), decision text not null, details jsonb not null default '{}'::jsonb, created_at timestamptz not null default now()
);
create table civicpulse_demo.feedback (
 id uuid primary key default gen_random_uuid(), report_id uuid not null references civicpulse_demo.reports(id) on delete cascade, citizen_id uuid not null references civicpulse_demo.users(id), confirmed boolean not null, rating integer check(rating between 1 and 5), comment text, created_at timestamptz not null default now()
);
create table civicpulse_demo.households (
 id uuid primary key default gen_random_uuid(), household_code text unique not null, ward_id uuid references civicpulse_demo.wards(id), address text not null, is_demo boolean not null default false
);
create table civicpulse_demo.waste_collections (
 id uuid primary key default gen_random_uuid(), household_id uuid not null references civicpulse_demo.households(id), worker_id uuid not null references civicpulse_demo.users(id), segregation_status text not null check(segregation_status in ('segregated','partly_segregated','mixed','no_waste','locked')), collected_at timestamptz not null default now(), note text, is_demo boolean not null default false
);
create index demo_reports_location_gix on civicpulse_demo.reports using gist(location);
create index demo_wards_boundary_gix on civicpulse_demo.wards using gist(boundary);
create index demo_reports_queue_idx on civicpulse_demo.reports(department_id,ward_id,status,due_at);
create index demo_reports_citizen_idx on civicpulse_demo.reports(citizen_id,created_at desc);
create index demo_reports_worker_idx on civicpulse_demo.reports(assigned_worker_id,status);
create index demo_history_report_idx on civicpulse_demo.report_status_history(report_id,created_at);
create index demo_media_hash_idx on civicpulse_demo.report_media(sha256);
create index demo_collections_household_idx on civicpulse_demo.waste_collections(household_id,collected_at);
do $$ declare t record; begin for t in select tablename from pg_tables where schemaname='civicpulse_demo' loop execute format('alter table civicpulse_demo.%I enable row level security',t.tablename); end loop; end $$;
revoke all on all tables in schema civicpulse_demo from public, anon, authenticated;
revoke all on all sequences in schema civicpulse_demo from public, anon, authenticated;
insert into civicpulse_demo.departments(code,name) values ('waste','Solid Waste Management'),('roads','Public Works'),('water','Water Supply'),('drainage','Drainage and Sanitation');
insert into civicpulse_demo.categories(code,name,department_id,sla_hours)
select v.code,v.name,d.id,v.hours from (values ('garbage','Garbage or dumping','waste',24),('missed_pickup','Missed waste pickup','waste',24),('mixed_waste','Mixed waste','waste',48),('waste_burning','Waste burning','waste',12),('public_toilet','Public toilet issue','drainage',24),('pothole','Pothole','roads',72),('water_leak','Water leak','water',24),('sewage','Sewage or drainage','drainage',24)) as v(code,name,dept,hours) join civicpulse_demo.departments d on d.code=v.dept;
