-- Run in the existing hosted project as postgres.
-- The returned verifier can be used as ASSIGNMENT_CRON_TOKEN_SHA256 in Vercel.
create extension if not exists pg_cron;
create extension if not exists pg_net;

select vault.create_secret(
    encode(extensions.gen_random_bytes(32), 'hex'),
    'civicpulse_assignment_cron',
    'CivicPulse production assignment cron bearer token'
)
where not exists (
    select 1 from vault.secrets where name = 'civicpulse_assignment_cron'
);

select cron.schedule(
    'civicpulse-production-retry-assignments',
    '*/5 * * * *',
    $job$
    select net.http_post(
        url := 'https://civicpulse-smart-api.vercel.app/api/internal/retry-assignments',
        headers := jsonb_build_object(
            'Authorization', 'Bearer ' || decrypted_secret,
            'Content-Type', 'application/json'
        ),
        timeout_milliseconds := 60000
    )
    from vault.decrypted_secrets
    where name = 'civicpulse_assignment_cron'
      and exists (
        select 1 from civicpulse_demo.reports r
        join civicpulse_demo.departments d on d.id = r.department_id and d.active
        where r.status in ('submitted', 'reopened')
          and r.assigned_worker_id is null and not r.follows_duplicate
          -- Production has no development-only wardless worker overrides.
          -- The API rechecks under the routing lock before assigning.
          and exists (
            select 1 from civicpulse_demo.users u
            where u.role = 'worker' and u.active and u.is_demo = r.is_demo
              and u.department_id = r.department_id
              and u.ward_id is not distinct from r.ward_id
              and (r.ward_id is not null or not exists (
                select 1 from civicpulse_demo.wards w
                where (left(w.code, 5) = 'DEMO-') = r.is_demo
              ))
              and u.capacity > (
                select count(*) from civicpulse_demo.assignments a
                where a.worker_id = u.id and a.ended_at is null
              )
          )
      );
    $job$
);

select encode(sha256(convert_to(decrypted_secret, 'UTF8')), 'hex') as verifier
from vault.decrypted_secrets
where name = 'civicpulse_assignment_cron';
