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
      );
    $job$
);

select encode(sha256(convert_to(decrypted_secret, 'UTF8')), 'hex') as verifier
from vault.decrypted_secrets
where name = 'civicpulse_assignment_cron';
