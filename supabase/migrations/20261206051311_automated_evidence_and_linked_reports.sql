alter table civicpulse_demo.reports
  add column follows_duplicate boolean not null default false,
  add constraint civicpulse_duplicate_follower check (
    not follows_duplicate or (duplicate_of is not null and assigned_worker_id is null)
  );

alter table civicpulse_demo.report_media add column visual_signature jsonb;
alter table civicpulse_demo.feedback add column review_event_id bigint unique
  references civicpulse_demo.report_status_history (id);

create index civicpulse_linked_reports_idx on civicpulse_demo.reports (duplicate_of)
  where follows_duplicate;
create index civicpulse_assignment_retry_idx on civicpulse_demo.reports (priority, created_at)
  where status in ('submitted', 'reopened') and assigned_worker_id is null and not follows_duplicate;
