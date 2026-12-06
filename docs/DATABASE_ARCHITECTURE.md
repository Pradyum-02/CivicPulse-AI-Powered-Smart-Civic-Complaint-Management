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
    reports o|--o{ reports : potential_duplicate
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

Registered reports require a valid citizen FK. Guest reports require a name, mobile number and unique SHA-256 hash of a randomly generated confirmation key. The guest FK is null. A composite FK ties each feedback record to its report's submission type. Guest intake photos have a null uploader, and the worker remains the uploader for every repair photo.

Both submission routes use the same MIME validation and JPEG conversion, CLIP inference, category check, duplicate detection, priority rules and routing transaction. A confident unrelated-image result prevents guest submission. Low-confidence results permit manual category selection, and an unavailable model is labeled as manual review. A match within 100 metres and the same category is eligible for an exact SHA-256 or perceptual match.

The assignment transaction uses PostGIS `ST_Covers`, preferring the smallest matching ward when boundaries overlap. Eligible active workers match department, ward and demo scope and have capacity. The lowest active workload wins. The shared transaction lock protects both automatic and manual assignment. If nobody qualifies, the complaint remains submitted.

```text
submitted → assigned → in_progress → pending_approval → pending_confirmation → resolved
```

Administrators can reject eligible complaints or return repair evidence to the worker. At pending confirmation the submitting citizen or the guest holding the private key can confirm or reopen. A row lock holds through feedback, transition history and assignment closure.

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

The tracking code and confirmation key are distinct. FastAPI sends the key once at submission and stores only its hash. Public tracking returns status and timestamps for timeline events. Guest phone numbers, names, internal notes, workers' contact details and raw AI outputs are outside that response.

Supabase keeps the hosted bucket private and stores images under `complaint-images/civicpulse-demo/reports/{id}/{before|after}/{uuid}.jpg`. The backend issues five-minute signed links after authorization. The database stores paths and fingerprints. Failed transactions check for a committed metadata row before deleting their generated object. The local profile uses loopback-only file storage and expiring HMAC links. Hosted mode requires the hosted services at preflight.

## Migrations

| Applied version | Changes |
| --- | --- |
| `20261205210418` | Original isolated schema and seeded routing catalog. |
| `20261205212744` | Image fingerprints and private revocable sessions. |
| `20261205215929` | Guest report, media and feedback compatibility, plus the unique Supabase administrator link. |
| `20261205223949` | Allows unique Supabase identity links for all application roles. |
| `20261205225209` | Adds the dedicated runtime role and its CivicPulse database grants and policies. |

All five versions are recorded on the designated project. Verify the ledger with `supabase migration list --linked`. For a fresh project, enable PostGIS in `extensions`, create the private bucket and review the target before applying pending migrations with `supabase db push --linked`. Keep `civicpulse_demo` outside exposed Data API schemas. The standalone Windows cluster applies the same SQL and records each version in its own ledger.
