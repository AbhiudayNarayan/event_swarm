# Architecture of v2

## The one idea that makes it trustworthy

Language models are good at understanding and writing. They are not reliable at arithmetic, permissions or knowing when to stop. So in v2 a model can never cause an effect in the real world. It can only suggest one.

1. **Ask.** The organiser writes a sentence, or a scheduled check notices a problem.

2. **Plan.** A model turns it into a typed plan. It picks from a fixed list of step types.

3. **Check.** Ordinary code tests the plan: does the session exist, is there an audience, is it within limits?

4. **Approve.** A person sees exactly what will happen, to whom, and approves that exact content.

5. **Execute.** A background worker does it once, even if the server restarts halfway.

6. **Record.** Who asked, what the model suggested, who approved, what happened. Nobody can edit this log.

If the AI provider is down, steps 1 and 2 are replaced by a normal form. **Every feature must work by hand.** An event in progress cannot wait for a model.

## The parts

|Part|Job|Technology|
|---|---|---|
|Web|Organiser console, public event pages, attendee pages,<br>check-in app|Next.js, TypeScript|
|API|All rules, permissions and data access|FastAPI, Python|
|Worker|Emails, imports, publishing, scheduled checks. Same code<br>as the API, started differently.|DBOS|
|Database|The single source of truth, including jobs, approvals and AI<br>conversations|PostgreSQL|
|Files|Uploads, certificates, exports|S3-compatible storage|
|AI|Planning, drafting, question answering|LangGraph with OpenAI, plus a<br>second provider as backup|

This is one API and one worker, not a set of microservices. A single well-organised codebase is easier to test, secure and run, and it scales by adding copies. Split a module out only when it needs to scale or be released separately.

## How sign-in works

1. The browser signs in on the Next.js site using Better Auth. The session lives in an httpOnly cookie, so page scripts cannot read it.

2. Browser calls go to /api/v1/* on the same site. Next.js exchanges the session for a token that lasts 15 minutes and forwards the call to FastAPI.

3. FastAPI checks the token’s signature against the public keys at /api/auth/jwks, then its issuer, audience and expiry.

4. FastAPI looks up the person’s role in its own memberships table. The role is **not** read from the token, so removing someone takes effect at once.

5. It sets app.org_id for that database transaction. PostgreSQL then hides every other organisation’s rows, even if a query forgets a filter.

Better Auth owns sign-in only. Organisations, invitations and roles belong to the API, next to the data they protect.

## Roles

|Can do|owner|admin|organizer|finance|checkin|viewer|
|---|---|---|---|---|---|---|
|Manage members<br>and billing|yes|members<br>only|||||
|Edit events, schedule,<br>people|yes|yes|yes||||
|Ask agents, create<br>proposals|yes|yes|yes|yes|||
|Approve messages<br>and schedule<br>changes|yes|yes|yes||||
|Approve refunds and<br>purchases|yes|||yes|||
|Check people in|yes|yes|yes||yes||
|View|yes|yes|yes|yes|assigned<br>event|yes|

## What each kind of action needs

These are starting values. They live in one policy file, and each organisation can make them stricter.

|Action|Who approves|Blocked automatically when|
|---|---|---|
|message.send_campaign|organizer|the audience is empty; a placeholder is unfilled; someone<br>unsubscribed; over the daily limit|
|message.send_campaign<br>to over 500 people|a second person<br>as well|the same rules apply|
|schedule.apply_changes|organizer|the solver finds a clash; a session has started; the schedule<br>changed since the proposal|
|social.publish|organizer|the text is too long for the channel; the account is not connected|
|payment.refund|finance|the amount is more than was paid; already refunded|
|purchase.approve|finance|over the remaining budget, unless a reason is given|

|Action|Who approves|Blocked automatically when|
|---|---|---|
|certificate.issue_batch|organizer|the person was not checked in|

A proposal expires after 24 hours, or when the data it was based on changes.

## Data model

Every table marked T has organization_id, row-level security and a tenant test. IDs are UUIDv7. The core tables are written out and tested in reference/schema.sql.

|Area|Tables|Notes|
|---|---|---|
|Identity|organizations, memberships, invitations|Better Auth keeps its own tables in a<br>separate authschema|
|Event|eventsT, roomsT, sessionsT, session_people<br>T, resourcesT|The database refuses to publish two<br>overlapping sessions in one room|
|People|peopleT, registrationsT, consentsT,<br>suppressionsT|One person per organisation, many<br>registrations. Consent is recorded with time<br>and wording.|
|Tickets|ticket_typesT, ordersT, paymentsT, refunds<br>T, ticketsT, checkinsT|Amounts in paise|
|Messages|templatesT, campaignsT, deliveriesT|One deliveriesrow per person per<br>campaign, enforced by a unique key|
|Hackathon|teamsT, submissionsT, rubricsT, scoresT,<br>conflicts_of_interestT||
|Operations|budget_linesT, expensesT, vendorsT,<br>purchasesT, logistics_itemsT, issuesT,<br>shiftsT||
|Sponsors|sponsorsT, sponsor_deliverablesT||
|Trust|action_proposalsT, audit_logT,<br>webhook_events|The audit log allows insert and read only|
|AI|agent_runsT, run_eventsT, ai_usageT,<br>documentsT, document_chunksT|Chunks hold embeddings (pgvector) and<br>search text|

## The contracts between stages

These let you work on parts separately and still combine them safely. Changing one needs a pull request that updates both sides.

|Contract|File|Made in|Used by|
|---|---|---|---|
|HTTP API|contracts/openapi.json, generated<br>from FastAPI. CI fails if it is out of<br>date or if a change breaks existing<br>clients.|Stage 2|3, 4, 5|
|Action kinds: name, payload shape, policy,<br>executor|apps/api/src/elswarm/approvals/<br>registry.py|Stage 2|3, 4|
|Run events for the live feed: run.started,<br>step.started, step.finished, proposal.created,<br>run.finished, run.failed|apps/api/src/elswarm/agents/<br>events.py|Stage 3|4|
|Agent tools: name, input, output, read or<br>propose|apps/api/src/elswarm/agents/tools.<br>py|Stage 3|3, MCP<br>server|
|Database schema|Alembic migrations, in one line of<br>history|Stage 2|all|

**Working on Stages 3 and 4 at the same time.** Agree on the endpoints first, add them to the API returning 501 Not Implemented, and regenerate the contract. The web team builds against mocks made from that contract (MSW) while the API team fills them in. Merge both to main at least twice a week behind feature flags.

## API rules

- Paths name everything: /api/v1/orgs/{org_id}/events/{event_id}/sessions. There is no “active event” on the server.

- Errors use one shape (RFC 9457): type, title, status, detail, request_id.

- Lists use cursors, with a default page of 50 and a maximum of 200.

- Any POST that creates an effect accepts an Idempotency-Key header. The same key with the same body returns the first answer.

- Updates send the version they were based on. If someone else changed it first, the answer is 409.

## Targets

I chose these as sensible goals for the first production release. Change them if your plans differ; S5-T05 tests against them.

|Measure|Target|
|---|---|
|Largest single event|10,000 registrations|
|Organisations|200, with 20 events live on the same day|
|Registration rush|100 completed registrations a minute for 10 minutes|
|Check-in|20 scans a second across all doors; under 1 second per scan; works with no internet|
|Normal page data|95% of requests under 300 ms|
|Campaign to 10,000<br>people|nobody gets it twice, even if a server is killed midway|
|Uptime|99.9% a month, about 43 minutes of downtime|
|Data loss in a disaster|at most 5 minutes; service back within 1 hour|
