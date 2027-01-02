# Stage 2: Platform

**Goal.** A foundation that many organisations can use at once, where data cannot leak between them and nothing happens without approval.

**You start with** Gate 1 passed. **You end with** a new API, database, login and worker, running next to v1, with v1’s data copied over. There is very little to look at yet.

**Rule for this stage.** v1 folders are frozen. New code goes in apps/api and apps/web.

**Order.** T01 to T07 in order. T08 to T11 can be done in parallel. T12 closes the stage.

## S2-T01 · Create the new structure

**Steps**

1. Create apps/api (Python 3.13, uv, src/ layout) and apps/web (Next.js, pnpm), as shown in AGENTS.md.

2. Add compose.yaml for development: PostgreSQL 18 with pgvector, a local S3-compatible store, and a mail catcher that shows sent email in a browser.

3. Add one command, make dev, that starts everything, and make check, that runs every check.

4. Read settings with pydantic-settings. If a required setting is missing, the app stops at start and names it. Keep .env.example complete.

5. Extend CI: API checks, web checks, and a test that the containers build.

6. Set package waiting periods: exclude-newer for uv and minimumReleaseAge for pnpm, both 7 days.

**Done when**

□ On a clean machine with Docker, make dev works using only the README.

□ CI finishes in under 10 minutes.

## S2-T02 · Database and migrations

**Copy from** reference/schema.sql.

**Steps**

1. Set up SQLAlchemy in async mode with psycopg, and Alembic.

2. Create two database logins: migrator owns the tables and is used only by migrations. app_user is used by the API and worker. It owns nothing and cannot bypass row security.

3. Write the core tables from the reference as migrations. Name every constraint.

4. Tests run on a real PostgreSQL 18 container, never SQLite.

5. Add a CI check that applies all migrations to an empty database, then to a copy of the previous release’s schema.

**Done when**

- [ ] All 16 checks in reference/tests/schema.test.mjs exist as Python tests and pass on version 18.

- [ ] Publishing two overlapping sessions in one room is refused by the database itself.

- [ ] app_user cannot create a table, change the audit log, or see rows when no organisation is set.

## S2-T03 · Keep organisations apart

**Fixes** B21.

**Why.** A leak between customers is the one mistake a business product rarely survives. So there are two independent locks: code checks membership, and the database hides the rows.

**Steps**

1. Add a dependency, org_session(org_id). It checks membership, opens a transaction, runs SELECT set_config('app.org_id', :id, true), and yields the session. The last argument makes the setting end with the transaction, so a shared connection cannot carry it to the next request.

2. This is the only way routes can get a database session. A test fails if a route asks for a raw one.

3. Background jobs receive organization_id as an argument and use the same function. 4. Write a test that builds two organisations with one row in **every** tenant table. For each GET, PATCH and DELETE route, try to reach the other organisation’s row. Expect 404, not 403, so the answer does not reveal that the row exists.

5. The test finds tables and routes automatically, so new ones are covered without editing it.

**Done when**

- [ ] The two-organisation test passes for every table and route.

- [ ] Removing a WHERE organization_id from a query, as an experiment, still leaks nothing.

- [ ] A test with 50 mixed requests for two organisations over 5 connections never mixes data.

## S2-T04 · Sign-in

**Steps**

1. Add Better Auth to apps/web, with its tables in an auth schema and its own database login.

2. Turn on: email with a verification link, Google, passkeys and two-factor. Require two-factor or a passkey for owner and finance.

3. Turn on the JWT plugin: 15-minute tokens, issuer and audience set to your own addresses, EdDSA keys, key rotation every 90 days.

4. In FastAPI, verify with PyJWT and the public key address. Accept only EdDSA. Check issuer, audience, expiry and subject. Cache keys for 10 minutes, and fetch again once if the key ID is unknown.

5. In Next.js, add the forwarding route /api/v1/* described in the architecture. It accepts same-site requests only. For anything that is not GET, it also checks the Origin header.

6. Limit sign-in attempts per address and per account. Do not reveal whether an email is registered.

7. Every page that needs sign-in checks it on the server, in the page or data layer. The Next.js proxy file may redirect, but it is not a security check.

**Done when**

- [ ] These are refused: expired token, wrong audience, wrong issuer, alg: none, a token signed with another key, no token.

- [ ] After sign-out, the session cannot be reused.

- [ ] No token or session value is visible to page scripts.

- [ ] A browser test covers sign-up, verify, sign-in, passkey and sign-out.

## S2-T05 · Organisations, roles and invitations

**Steps**

1. Tables and endpoints for organisations, memberships and invitations.

2. Write the role table from the architecture document as one Python dictionary, PERMISSIONS. Routes ask for a permission such as schedule:edit, never for a role name.

3. Invitations: a random single-use link, valid 7 days, tied to one email address. Store only a hash of it.

4. An organisation always has at least one owner. Only an owner can make another owner.

5. Every change goes to the audit log.

**Done when**

- [ ] A test checks every permission against every role and matches the table in the document.

- [ ] A person removed from an organisation is refused on their next request.

- [ ] An invitation cannot be used twice, by another address, or after 7 days.

## S2-T06 · Events, rooms, sessions and people

**Steps**

1. Build the modules events and people with full create, read, update and delete.

2. Store real times with the event’s time zone. The user types “9:00 on Day 1”, and the server converts it.

3. Sessions have several people with a part to play: speaker, host, judge or mentor. “All Teams” is an audience, not a speaker.

4. Schedule changes are saved as numbered versions, so any version can be compared and restored.

5. Updates carry version. If someone else saved first, return 409 with the newer data.

6. When a session is published, check for speaker clashes in code. Room clashes are refused by the database. Turn that database error into a clear message naming both sessions.

7. Follow the API rules in the architecture document. Generate contracts/openapi.json in CI, and fail if it is out of date or breaks existing clients.

**Done when**

- [ ] Two people edit one session at the same time: the second sees the first one’s change and loses nothing.

- [ ] An event in Asia/Kolkata and one in America/New_York show correct local times, including across a daylight-saving change.

- [ ] Schemathesis runs against the API contract and finds no server errors.

## S2-T07 · Approvals and the audit log

Copy from reference/actions.py.

**Why.** This is the heart of the product. Build it before any agent exists.

**Steps**

1. Create the registry. Each kind of action declares its payload shape, who may approve, its limits, a function that builds the preview, and a function that carries it out.

2. Endpoints: create a proposal, list, read with full preview, approve, reject.

3. Approving stores the hash of the exact content. The worker calculates it again before acting and stops if it differs.

4. Editing a proposal creates a new one and closes the old one. Approved content never changes.

5. Proposals expire after 24 hours, or when their underlying data changes version.

6. Add a stop switch for each organisation and one for the whole system. When it is on, nothing is carried out. Check it immediately before each effect.

7. Write to the audit log in the same transaction as the change, so neither can exist without the other.

8. Each night, save a hash of the day’s audit rows to separate storage, so tampering can be detected.

**Done when**

- [ ] Every transition not in the allowed list is refused, by code and by the database.

- [ ] An agent: identity cannot approve, even with a direct SQL insert.

- [ ] Content changed after approval is not carried out.

- [ ] 20 approvals of one proposal at the same moment carry it out once.

- [ ] With the stop switch on, an already approved action does not run.

## S2-T08 · Background jobs that survive a crash

**Copy from** reference/campaign.py.

**Steps**

1. Add DBOS using the same PostgreSQL server but its own schema. Run the worker as a separate process.

2. Create three queues: email, ai and default. Give each its own speed limit, so a large campaign cannot block a small urgent job.

3. Every job has a fixed ID based on what it does. Starting it twice does nothing.

4. Read the note about “attempting” at the top of the reference file. Use that pattern for every call to an outside service that cannot recognise repeats.

5. Add a page for owners that lists failed jobs with a retry button.

6. On shutdown, finish the current step before stopping.

**Done when**

- [ ] A test starts a 200-person campaign, kills the worker with kill -9 partway, restarts it, and finds that nobody received two emails. At most the emails in progress are marked unknown.

- [ ] A message about a delayed session goes out while a 10,000-person campaign is running.

## S2-T09 · Files

**Steps**

1. Upload straight to storage with a signed address that is valid for 5 minutes. Set the size and type limits in the signature.

2. Name files with a random ID. Keep the original name only as text in the database.

3. Before a file can be used, a job checks its real type, its size and, with ClamAV, for viruses.

4. Files are private. Downloads use signed addresses that expire.

5. Process CSV, Excel and PDF files in the worker with limits on memory, time and unpacked size.

**Done when**

- [ ] A program renamed to .csv, a zip bomb and a 200 MB file are all refused with a clear message.

- [ ] One organisation cannot open another’s file, even with its ID.

## S2-T10 · Import people and schedules

**Steps**

1. Four steps: upload, match columns, check, confirm. Nothing is written before the last step.

2. Read CSV and Excel with code. Use a model only to suggest which column is which, and to read free text. Show its suggestion for a person to confirm.

3. The check screen shows new, changed, duplicate and broken rows. Broken rows can be downloaded with a reason beside each.

4. Match people by normalised email within the organisation. Never merge two people automatically because their names match.

5. An import can be undone for 24 hours, if nothing else has used those rows.

**Done when**

- [ ] Importing the same file twice adds nothing the second time.

- [ ] 10,000 rows import without blocking the API.

- [ ] Rows with Hindi names, commas, quotes and line breaks import correctly.

## S2-T11 · Copy v1 data across

**Steps**

1. Write a script that reads MongoDB and writes through the new service functions, so all rules apply. It can be run again safely.

2. Before writing, it reports everything unclear: an event date such as “Oct 12 - Oct 14”, sessions with no day, people with no email. A person answers these in a small file. The script never guesses.

3. Budget entries exist twice in v1: inside the event and in budget_entries. Compare them and report differences.

4. After copying, print counts and money totals for both sides.

**Done when**

- [ ] Counts and totals match, or each difference is explained in the report.

- [ ] Running it twice changes nothing.

- [ ] It has been rehearsed on a restored backup, not on live data.

## S2-T12 · See what is happening

**Steps**

1. Write logs as JSON with request_id, organisation ID, user ID and duration. Never log email addresses, message text or tokens. Add a test for that.

2. Add OpenTelemetry to the API, database and jobs, so one request can be followed from browser to worker.

3. Add Sentry to both apps, with personal data removed before sending.

4. Add /healthz (the process is alive) and /readyz (the database is reachable and migrations are up to date).

5. Deploy the API, worker and web app to a staging environment on Render.

**Done when**

□ Given a request ID from an error screen, you can find its logs and trace within a minute.

□ Staging updates by itself after each merge to main.

## Gate 2

- [ ] Two organisations use staging at the same time. A deliberate attempt to cross between them, by a fresh AI session told to break in, fails.

- [ ] The kill test in S2-T08 passes three times in a row.

- [ ] A proposal can be created, approved, carried out and found in the audit log using only the API.

- [ ] v1 data is in staging and the totals match.

- [ ] contracts/openapi.json is reviewed and tagged contract-v1. Stages 3 and 4 can now start side by side.
