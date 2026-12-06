# CivicPulse database architecture

FastAPI owns authorization and uses schema-qualified SQLAlchemy queries in `civicpulse_demo`. PostGIS is installed in `extensions`. The designated project is `xwpxdawskbnmqpryzaoe` and the original 19 tables under `public` remain outside the application's scope.

The hosted backend uses the dedicated `civicpulse_app` PostgreSQL role over TLS. Its row-access policies apply only to that role. Explicit table grants limit writes to operations the app performs. Database administration and seeding use a separate operator connection.

```mermaid
erDiagram
    departments ||--o{ categories : routes
    departments ||--o{ reports : receives
    departments o|--o{ users : employs
    wards o|--o{ users : covers
    wards o|--o{ reports : contains
    categories ||--o{ reports : classifies
    users o|--o{ reports : submits
    users o|--o{ reports : handles
    reports o|--o{ reports : follows
    users ||--o{ sessions : authenticates
    reports ||--o{ report_media : documents
    users o|--o{ report_media : uploads
    reports ||--o{ report_status_history : records
    users o|--o{ report_status_history : acts
    reports ||--o{ assignments : allocates
    users ||--o{ assignments : works
    users o|--o{ assignments : assigns
    reports ||--o{ ai_assessments : assesses
    reports ||--o{ feedback : receives
    users o|--o{ feedback : responds
    wards o|--o{ households : covers
    households ||--o{ waste_collections : records
    users ||--o{ waste_collections : collects
```

| Table | Purpose |
| --- | --- |
| `users` | App identities and role, ward, department and workload capacity. Unique `supabase_auth_id` explicitly links a hosted Auth identity. |
| `departments`, `categories` | Routing configuration and service-level hours. |
| `wards` | Optional PostGIS multipolygons for assignment. |
| `reports` | Tracking code, category, original owner or guest details, PostGIS geography, workflow state, due date and optional duplicate. |
| `report_media` | Private path and image fingerprints for original and repair photos. |
| `report_status_history` | Status transitions, timestamps, notes and optional actor. |
| `assignments` | Worker allocations and their end times. A partial unique index permits one open assignment per report. |
| `ai_assessments` | Genuine inference scores and rule-based decisions recorded for each complaint. |
| `feedback` | Confirmation or reopening from the report's submitter. |
| `sessions` | Revocable application sessions with an expiration timestamp. |
| `households`, `waste_collections` | Collection rounds by household, segregation status and worker. |

## Identity and authorization

App-managed citizen and worker passwords use Argon2id. In hosted mode, email sign-in uses the Supabase Auth SDK and verifies the access token with Auth `get_user`. FastAPI reads the active application role using the explicit `supabase_auth_id`, or the application primary key when it matches the verified Auth UUID and no explicit mapping takes precedence. The dedicated admin endpoint also requires the administrator role.

The server exchanges the verified identity for an HttpOnly, same-site CivicPulse session limited to the remaining Supabase token lifetime and one hour. The Supabase token stays on the server. Protected requests check the current identity link, application role and active status. Logout revokes the CivicPulse session. Hosted admin and explicitly linked accounts use Supabase credentials. [Supabase Auth user verification](https://supabase.com/docs/reference/python/auth-getuser)

`scripts/provision_admin.py` uses the official SDK's Auth Admin API, verifies the intended account before reconciling it, and associates its Auth UUID with one demo administrator row. Hosted accounts marked as demos cannot sign in with `APP_ENV=production`. [Supabase Auth administrator creation](https://supabase.com/docs/reference/python/auth-admin-createuser)

## Intake, assignment and resolution

Registered reports require a valid citizen FK. Guest reports require a name, mobile number and a unique SHA-256 hash of a randomly generated confirmation key. The guest FK is null. A composite FK ties feedback to its report's submission type. Guest intake photos have a null uploader, and the worker remains the uploader for every repair photo.

Both submission routes decode and normalize JPEG, PNG or WebP images and check contrast, entropy, edges and blur before inference. CLIP ranks civic categories alongside several unrelated classes. For uncertain predictions, the server checks local texture and verifies whether separate regions support the same category. Both routes reject invalid, unrelated or uncertain photos before storage or database writes. A category mismatch returns a proposed category for correction.

An image match requires an active report of the same category, demo scope and ward, created within 30 days and within 100 metres. The image must have an identical SHA-256 or meet the dHash, pHash and color histogram thresholds together. Older reports without the additional signature can still match exactly. Linked reports retain their own access and photo, receive no assignment and mirror the original status with private timeline events. The owner of the original decides whether to confirm or reopen.

The assignment transaction uses PostGIS `ST_Covers` and prefers the smallest overlapping ward. Active workers must match department, ward and demo scope and have capacity. A shared advisory lock serializes changes to assignment and capacity. A background task retries eligible queued complaints every 30 seconds in priority and arrival order. Ordinary complaints outside mapped wards remain queued. In the hosted demo with zero demo wards, wardless demo complaints can route to wardless demo workers in the same department. Sewage and burning waste have high priority due to health risk. Other intake categories use standard priority and their configured service-level target.

```text
submitted → assigned → in_progress → pending_confirmation → resolved
```

The worker proof route locks the complaint and checks the assigned account, active assignment and workflow status before decoding. ORB and contrast-normalized SIFT match the before and after scene using robust geometric fitting. CLIP evaluates category-specific cleared, unresolved and unclear prompts. Failed checks record an assessment and leave the complaint in progress. Successful checks write the media reference, verified assessment, remarks, status and history together. Legacy `pending_approval` rows remain reviewable. Admin rechecks can apply current verification, or an administrator can record a reason for an exceptional decision.

The citizen or guest confirms or reopens the specific status event associated with the reviewed evidence. An event can have one feedback entry. Report row locks keep transitions, feedback and assignment state consistent. Confirmation records a resolution timestamp and closes the assignment. Reopening retains earlier evidence and keeps or selects an eligible worker, or returns the complaint to the queue.

## API and storage

| Route | Access and data |
| --- | --- |
| `/api/auth/*` | Citizen registration, app-managed login, hosted email sign-in, dedicated administrator sign-in and session revocation. |
| `/api/guest/catalog`, `/api/guest/analysis`, `/api/guest/reports` | Public category list, rate-limited analysis and guest intake. |
| `/api/reports`, `/api/reports/{id}/*` | Protected citizen and worker access, review steps, photo access and timeline. |
| `/api/track/{code}` | Rate-limited projection of the code, category, department, status and timelines. |
| `/api/track/{code}/evidence`, `/api/track/{code}/resolution` | Rate-limited POSTs. The tracking code and private confirmation key together authorize evidence access or the pending guest decision. |
| `/api/admin/*` | Admin-only paginated queue, worker and department filters, metrics, staff and assignment management. |
| `/api/waste` | Collection logging for eligible workers. |

New public IDs use 50 random bits and the existing unique database constraint. Collisions get bounded transactional retries. The private key has 80 random bits, is issued once and is stored as a SHA-256 hash. FastAPI compares hashes in constant time and rate-limits requests by client and by complaint across the single API process. The legacy formats remain readable. Public tracking returns the code, category, department, linked flag, status and timeline timestamps.

Supabase keeps the hosted bucket private and stores images under `complaint-images/civicpulse-demo/reports/{id}/{before|after}/{uuid}.jpg`. The backend issues five-minute signed links after authorization. The database stores paths and fingerprints. Failed transactions check for a committed metadata row before deleting their generated object. The local profile uses loopback-only file storage and expiring HMAC links. Hosted mode requires the hosted services at preflight.

## Migrations

| Applied version | Changes |
| --- | --- |
| `20261205210418` | Original isolated schema and seeded routing catalog. |
| `20261205212744` | Image fingerprints and private revocable sessions. |
| `20261205215929` | Guest report, media and feedback compatibility, plus the unique Supabase administrator link. |
| `20261205223949` | Allows unique Supabase identity links for all application roles. |
| `20261205225209` | Adds the dedicated runtime role and its CivicPulse database grants and policies. |
| `20261206051311` | Adds duplicate links, visual signatures, the assignment retry index and feedback uniqueness per repair review. |

The hosted and local ledgers carry the same versions. Verify the hosted ledger with `supabase migration list --linked`. For a fresh project, enable PostGIS in `extensions`, create the private bucket and review the target before applying pending migrations with `supabase db push --linked`. Keep `civicpulse_demo` outside exposed Data API schemas.
