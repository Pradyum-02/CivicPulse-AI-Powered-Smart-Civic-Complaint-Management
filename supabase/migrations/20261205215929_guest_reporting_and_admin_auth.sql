alter table civicpulse_demo.users
  add column supabase_auth_id uuid unique,
  add constraint civicpulse_admin_auth_role check (supabase_auth_id is null or role = 'admin');

alter table civicpulse_demo.reports
  alter column citizen_id drop not null,
  add column submission_type text not null default 'registered',
  add column guest_name text,
  add column guest_phone text,
  add column guest_tracking_token_hash text unique,
  add constraint civicpulse_report_submitter check (
    (submission_type = 'registered' and citizen_id is not null and guest_name is null
      and guest_phone is null and guest_tracking_token_hash is null)
    or
    (submission_type = 'guest' and citizen_id is null
      and guest_name is not null and char_length(btrim(guest_name)) between 2 and 100
      and guest_phone is not null and guest_phone ~ '^\+?[0-9]{8,15}$'
      and guest_tracking_token_hash is not null and guest_tracking_token_hash ~ '^[0-9a-f]{64}$')
  ),
  add constraint civicpulse_report_submission_type_key unique (id, submission_type);

alter table civicpulse_demo.report_media
  alter column uploaded_by drop not null,
  add constraint civicpulse_media_uploader check (uploaded_by is not null or kind = 'before');

alter table civicpulse_demo.feedback
  alter column citizen_id drop not null,
  add column submission_type text not null default 'registered',
  add constraint civicpulse_feedback_submitter check (
    (submission_type = 'registered' and citizen_id is not null)
    or (submission_type = 'guest' and citizen_id is null)
  ),
  add constraint civicpulse_feedback_report_submitter foreign key (report_id, submission_type)
    references civicpulse_demo.reports (id, submission_type) on delete cascade;
