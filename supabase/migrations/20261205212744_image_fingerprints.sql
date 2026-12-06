alter table civicpulse_demo.report_media
  add column perceptual_hash text check (perceptual_hash ~ '^[a-f0-9]{16}$');

create table civicpulse_demo.sessions (
  id uuid primary key,
  user_id uuid not null references civicpulse_demo.users(id) on delete cascade,
  expires_at timestamptz not null
);
create index civicpulse_sessions_expiry_idx on civicpulse_demo.sessions(expires_at);
alter table civicpulse_demo.sessions enable row level security;
revoke all on civicpulse_demo.sessions from public, anon, authenticated;
