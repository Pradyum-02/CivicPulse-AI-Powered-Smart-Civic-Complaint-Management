# CivicPulse Phase 2 test report

Executed on 6 December 2026 in Windows, using Python 3.11, Node.js 24, Google Chrome and local PostgreSQL 17.12 with PostGIS 3.7.0.

## Regression and browser verification

| Check | Result |
| --- | --- |
| Pre-change baseline | 8 backend tests and 2 Chrome tests passed. Frontend lint, build and local health also passed. |
| Phase 2 backend | 12 passed. Four hosted-only checks skipped in the local run. The suite covered session revocation, admin roles and pagination, registration, automatic and manual assignment, concurrent capacity, guest validation and rate limiting, private tracking, confirmation, rejection, reopening, CLIP, duplicate detection, analytics and waste logging. |
| Phase 2 frontend | ESLint and the Vite production build passed. The existing project uses JavaScript and has no separate type-check command. |
| Phase 2 Playwright | **5 passed** in Chrome, including administrator directory creation and editing along with the registered, guest and mobile flows. |
| Registered browser flow | The citizen submitted a complaint, a worker uploaded repair evidence, an administrator approved it, and the citizen confirmed it. |
| Guest browser flow | The guest submitted without signing in, selected and corrected a location, tracked the report, and reviewed the approved photos and confirmed the repair using the separate private key. A wrong key was denied. |
| Responsive browser checks | Passed at 320, 375, 390, 414, 768, 1024 and 1440 pixels. Chrome verified the report and track buttons stayed visible and separate and that there was no horizontal overflow. |
| Local database verification | Both browser workflows reached `resolved`. Each had six ordered status events, two photos, a confirmation and a closed assignment. The verifier removed the exact test complaints, image objects, registration and directory entries created by Playwright. |
| Local launch | The application and classifier passed health checks after restart. Chrome opened the public homepage. CivicPulse was opened as its own VS Code window. |

Local pytest emitted one Starlette test-client deprecation warning.

## Hosted verification

- Supabase MCP applied and verified migration `20261205215929_guest_reporting_and_admin_auth`. The catalog confirmed the new ownership constraints, a private bucket and 19 pre-existing public tables.
- A transactional MCP check inserted a synthetic guest report and feedback, verified its PostGIS distance query, rolled back the changes and confirmed no test rows remained.
- The designated administrator's confirmed Supabase Auth account was verified through live email/password sign-in and access-token validation. Its UUID was linked to the existing active `admin` demo row in `civicpulse_demo`.
- The separate live test run recorded **1 passed and 3 skipped**. The skipped tests require direct application PostgreSQL access, the Storage secret or both. The default hosted startup stopped with a clear missing-configuration message naming `DATABASE_URL` and `SUPABASE_SECRET_KEY`.
- The two complete browser flows used the explicitly selected local profile. Hosted FastAPI PostgreSQL and Storage end-to-end verification was pending at that point.

## Workspace cleanup

Workspace usage went from **1,100,850,785 bytes** before Phase 2 to **995,654,702 bytes** at cleanup, a reduction of about **105 MB**. The measurements include the local database, installed dependencies and model. The project retains its PostgreSQL data and a single ONNX weights file. Old browser artifacts, regenerable Python caches and an unused diagnostic dependency were removed. VS Code Explorer exclusions hide generated dependencies, model caches, logs and test outputs.

Commands are in the [README](../README.md), and browser evidence lives under the ignored `.runtime/qa/phase2/` directory.

## Hosted staff account integration

| Login tested individually | Live Supabase Auth | Application role |
| --- | --- | --- |
| `admin@gmail.com` | Passed | Admin |
| `officer@gmail.com` | Passed | Public Works worker |
| `worker@gmail.com` | Passed | Solid Waste Management worker |

- All three access tokens were verified by Supabase Auth, and all three hosted role links matched their Auth UUIDs. Migration `20261205223949_supabase_role_accounts` was applied to the hosted and local migration histories.
- **15 backend tests passed** using local PostgreSQL. Three exercised the FastAPI endpoints against live Supabase Auth with temporary PostgreSQL role and report fixtures. They verified the admin dashboard endpoints, both worker queues, worker progress updates, cross-worker and admin access denial, and logout. Four hosted-only checks were skipped in this local-profile run.
- **6 Chrome tests passed** on the restarted local application, including role redirects, protected workspace routes, and the existing citizen and guest resolution flows. Frontend lint and build passed. Both completed browser reports were verified directly in local PostgreSQL before removing the test records and images.
- A separate hosted PostgreSQL transaction verified the pothole and waste worker selections, assignment records, and PostGIS location reads. The transaction rolled back, and no verification reports remained.
- The hosted application startup was attempted. `DATABASE_URL` and `SUPABASE_SECRET_KEY` were absent at that point, so the Chrome restart used the explicitly selected local profile.

## Hosted runtime cutover

The failure was reproduced in Google Chrome. `POST /api/auth/admin/login` returned HTTP 401 with “Invalid administrator login ID or password.” FastAPI was running in local mode and looking for a local password. The private backend environment had a working Supabase publishable key and Storage secret key, and its PostgreSQL URL was blank.

A dedicated `civicpulse_app` PostgreSQL login was provisioned under migration `20261205225209`. Its direct TLS connection, PostGIS access and lack of read access to the existing public tables were checked before saving the URL in the ignored `backend/.env`. The hosted preflight and an unflagged `start.ps1` restart both passed. The browser's health endpoint reported `mode=hosted` and `storage=supabase`.

| Chrome action against the running application | Verified result |
| --- | --- |
| Administrator sign-in | HTTP 200, redirected to the Administrator overview and loaded the admin metrics. |
| Public Works officer sign-in | HTTP 200, redirected to the worker dashboard, received the guest pothole complaint and could retrieve its photo. Admin metrics returned HTTP 403. |
| Solid Waste Management worker sign-in | HTTP 200, redirected to the worker dashboard, received the guest garbage complaint and uploaded repair proof. Admin metrics returned HTTP 403. |
| Citizen registration and subsequent login | The citizen could sign back in, file a report, load the uploaded photo and track the report. |
| Guest assignment and tracking | Both guest complaints routed automatically to the expected worker. The administrator loaded both repair photos and approved the garbage report. Public tracking reflected the approval. |

Direct Supabase queries confirmed one new registered citizen, three labeled verification reports, two active assignments and four corresponding objects in the private bucket. The existing records were preserved. The browser and backend remained on the hosted profile at completion.

## AI automation upgrade, 6 December 2026

### Worker permission error

In the pre-fix hosted browser, a worker opened an assigned complaint and previewed the repair photo. Signing in as the administrator in a second tab replaced the shared HttpOnly session cookie. The first tab still rendered the worker workspace. Its request to the correct worker proof endpoint returned HTTP 403 and the backend saw the administrator session. The hosted UUID links and complaint assignment were valid. CivicPulse now refreshes the displayed identity across tabs and checks that an actor-bound request matches the authenticated cookie. In Chrome, the old workspace closed and an intentionally stale request returned HTTP 409.

### CPU image evaluation

The benchmark retains the original quantized CLIP ViT-B/32 and compares its original rules with the new file, image quality, semantic and regional checks. Twenty holdout inputs included eight labeled civic images and twelve invalid or unrelated inputs. Sources, licenses and crops are recorded in the manifest. Synthetic inputs include solid screens, a spot, blur, corrupt bytes and one dimmed pothole photograph. The genuine pair used to calibrate geometry is reported separately. [Evaluation manifest](../scripts/evaluation_sources.json)

| Holdout result | Original classifier and guest policy | Upgrade |
| --- | ---: | ---: |
| Correct civic category | 4/8 (50.0%) | 7/8 (87.5%) |
| Macro precision | 0.50 | 1.00 |
| Macro recall | 0.47 | 0.93 |
| Macro F1 | 0.43 | 0.96 |
| Invalid or unrelated blocked | 6/12 | 12/12 |
| False acceptance | 50.0% | 0.0% |
| False rejection of civic photos | 0.0% | 12.5% |
| CPU median / p95 | 105 / 124 ms | 139 / 697 ms |

The original guest policy admitted cases the model could classify only tentatively. Current accuracy treats a request for another photo as an abstention. CPU timings cover image assessment after decoding, without network time. The sample is small and several supported classes lack enough labeled examples to estimate per-class accuracy.

- The image duplicate check matched an exact copy and a resized, recompressed copy, and separated both unrelated pairs.
- The genuine pothole pair passed repair verification in about 480 ms on CPU. A genuine rubbish cleanup pair from different viewpoints triggered a retake request. The pipeline refused all five negative pairs, including the original photo, unrelated photos and a blurred after-photo.
- Geometry and semantic checks support evidence review. They cannot determine whether every image is authentic, infer a missed pickup from collection timing or reliably match locations from sharply different viewpoints.

### Real Chrome and hosted Supabase

- The administrator, Public Works officer and Solid Waste Management worker each signed in through Chrome using their existing Supabase Auth accounts. An unrelated worker's proof request returned 404. The worker's confirmation and admin requests returned 403. An unrelated citizen's complaint request returned 404.
- In Chrome, black, white, random-spot and unrelated selfie submissions returned 422. An uncertain drain image invoked the regional check and requested another photo. A deliberate category mismatch returned a pothole suggestion.
- A guest and a registered citizen each submitted a pothole report with an empty description. The reports were assigned to the Public Works officer, and both reached citizen confirmation through verified after-photos. The signed images loaded after refresh. Both reporters confirmed resolution in Chrome. The guest also reopened before confirming, the stale feedback request was denied, and a repeated confirmation created no extra feedback.
- The guest's private key unlocked the original photo before repair and both photos after verification. Another complaint’s key was denied. Repeated attempts received HTTP 429. A linked duplicate followed the original through reopening and resolution with no worker assignment.
- The Solid Waste worker submitted evidence for their assigned complaint. Verification asked for a retake because the tested cleanup photos showed different viewpoints. Supabase confirmed the complaint remained in progress with the original photo, the verification assessment and its active assignment. This test covered the retake path for Solid Waste.
- Direct hosted queries confirmed the resolved reports, review history, hashed-key workflow, feedback, closed assignments and ten private QA image objects. Cleanup removed the seven exact QA reports, two QA citizen accounts and ten QA images. Subsequent queries returned zero matching QA rows and objects. The hosted bucket remained private and all 19 pre-existing public tables remained present.
- The additive migration `20261206051311` is recorded in both the hosted and local ledgers. Earlier approval records retain their evidence and status until explicitly reviewed.

### Regression checks and workspace size

The backend passed 12 workflow tests, three tests of live Supabase Auth with isolated local assignments, and four hosted Auth, PostgreSQL or Storage checks. Frontend ESLint and the production build passed. All six automated Chrome regressions passed on the explicit local profile, with separate headed Chrome verification against hosted Supabase as described above. The local verifier confirmed both five-event workflows and removed their test rows and photos.

The workspace measured 1,277,980,884 bytes at the start. Immediately before cleanup it measured 1,410,449,917 bytes. Removing 7,465,795 bytes of transient source downloads and search results brought it to 1,402,984,122 bytes. Measurements include the browser profiles, the local database, installed dependencies and fixtures. The runtime retains one ONNX model and the required OpenCV installation.
