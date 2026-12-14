create index civicpulse_media_report_kind_idx
    on civicpulse_demo.report_media (report_id, kind, created_at desc, id desc);
create index civicpulse_active_worker_idx
    on civicpulse_demo.assignments (worker_id) where ended_at is null;
create index civicpulse_recent_reports_idx
    on civicpulse_demo.reports (created_at desc, id);
