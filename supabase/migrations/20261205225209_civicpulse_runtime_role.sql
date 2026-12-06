-- The application connects through this role. Set its password separately.
create role civicpulse_app
  nologin nosuperuser nocreatedb nocreaterole noinherit nobypassrls
  connection limit 12;

alter role civicpulse_app set search_path = pg_catalog, extensions;
grant connect on database postgres to civicpulse_app;
grant usage on schema civicpulse_demo, extensions to civicpulse_app;

grant select on civicpulse_demo.categories, civicpulse_demo.wards,
  civicpulse_demo.households to civicpulse_app;
grant select, insert, update on civicpulse_demo.users, civicpulse_demo.departments,
  civicpulse_demo.reports, civicpulse_demo.assignments to civicpulse_app;
grant select, insert on civicpulse_demo.report_media, civicpulse_demo.report_status_history,
  civicpulse_demo.ai_assessments, civicpulse_demo.feedback, civicpulse_demo.waste_collections to civicpulse_app;
grant select, insert, delete on civicpulse_demo.sessions to civicpulse_app;
grant usage on sequence civicpulse_demo.report_status_history_id_seq to civicpulse_app;

do $$
declare app_table text;
begin
  foreach app_table in array array[
    'users', 'departments', 'wards', 'categories', 'reports', 'assignments',
    'report_media', 'report_status_history', 'ai_assessments', 'feedback',
    'households', 'waste_collections', 'sessions'
  ] loop
    execute format(
      'create policy civicpulse_app_access on civicpulse_demo.%I to civicpulse_app using (true) with check (true)',
      app_table
    );
  end loop;
end $$;
