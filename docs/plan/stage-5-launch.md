# Stage 5: Launch

**Goal.** Prove that it is reliable, scalable and trustworthy, using measurements and drills. **You start with** Gates 3 and 4 passed. **You end with** a production service that paying customers can use.

**Rule for this stage.** A claim counts only with evidence. “We have backups” means nothing until you have restored one.

**Order.** T01 to T04 first. T05 to T10 in any order. T11, then T12.

## S5-T01 · Production hosting as code

**Steps**

1. Describe everything in OpenTofu: network, load balancer, ECS Fargate services for web, API and worker, RDS PostgreSQL across two zones, S3, SES, secrets, alarms. Region: Mumbai (ap-south-1).

2. Use separate AWS accounts for staging and production. People sign in through single sign-on with two-factor. Nobody uses the root account.

3. The database has no public address. Only the API and worker can reach it.

4. Each service has its own role with only the access it needs. Only the worker can send email.

5. Run at least 2 copies of web and API in different zones, and 2 workers.

6. Put Cloudflare in front. The load balancer accepts traffic only from it.

7. Set budget alerts at 50%, 80% and 100% of the monthly amount you choose. Get a cost estimate before creating anything.

**Done when**

□ Staging can be destroyed and rebuilt from code by following the document.

□ Stopping one zone’s services does not interrupt users.

## S5-T02 · Safe releases

**Steps**

1. Build each container once, scan it, sign it, list its contents (SBOM), and use the same one in staging and production.

2. GitHub gets short-lived access to AWS. No long-lived keys are stored.

3. Order of a release: database additions, API and worker, web. Remove old columns in a later release.

4. Send a new version to a small share of traffic first. Go back automatically if errors or slowness rise.

5. Production needs a person’s approval.

6. Use feature flags to turn off a feature without a release.

**Done when**

- [ ] A deliberately broken release goes back by itself within 5 minutes, and users see no more than a few errors.

- [ ] A release during a running campaign neither loses nor repeats a message.

## S5-T03 · Secrets and keys

**Steps**

1. Keep secrets in AWS Secrets Manager. Containers read them at start.

2. List each secret with its owner, its use and how to change it.

3. Practise changing each one without downtime, including the ticket-signing key: scanners accept the old and new public keys for a while.

4. Encrypt stored tokens for connected accounts with a separate key.

5. Turn on GitHub push protection for secrets.

**Done when**

□ Every secret has been changed once in staging, following only the written steps.

## S5-T04 · Know before users do

**Steps**

1. Set service goals from the targets table: uptime, page speed, check-in success, message delay, AI success.

2. Alert on what users feel, not on processor load. Every alert says what is wrong and links to the steps for fixing it.

3. Test the main journeys from outside every minute: sign in, open an event, register, verify a ticket.

4. Dashboards: service health, one live event, AI cost and quality, messages.

5. Watch the AI in production: approval rate, how much people edit drafts, unanswered questions, cost for each organisation.

6. Publish a status page on a different provider.

**Done when**

- [ ] Break five things on purpose in staging. Each one alerts within 3 minutes with a useful message.

## S5-T05 · Load tests

**Steps**

1. Fill staging with realistic data: 200 organisations, 2,000 events, 1 million registrations.

2. Test with k6 or Locust: a registration rush, 20 scans a second, 5,000 people opening the schedule after an announcement, a 10,000-person campaign, and 50 agent runs at once.

3. Use fake versions of Razorpay, SES, Meta and the AI providers. Do not load-test their services.

4. Check slow queries with EXPLAIN ANALYZE. Add indexes that fit, including organization_id as the first column.

5. Set the connection pool, copies and scaling rules from these numbers.

6. Then double the load to see what breaks first. Write it down.

**Done when**

□ Every target in 01-architecture.md is met for 30 minutes, and the report is saved. □ You know the first limit and what to do when you approach it.

## S5-T06 · Caching and limits

**Steps**

1. Add Valkey for shared rate limits and short-lived caching. If it is down, the service gets slower and still works.

2. Cache public event pages at Cloudflare for 60 seconds, and clear them when a schedule is published.

3. Never cache a personal page in a shared cache. Add a test.

4. Set limits by address, person, organisation and AI cost. Return 429 with the waiting time.

**Done when**

- [ ] With Valkey stopped, all browser tests still pass.

- [ ] A script sending 1,000 requests a second to the registration form does not slow other organisations.

## S5-T07 · Backups and disaster

**Steps**

1. Turn on point-in-time recovery for 14 days and a daily copy in another AWS region and account, which the production account cannot delete.

2. Keep S3 file versions.

3. Write the recovery steps so that a tired person can follow them at 3 a.m.

4. Practise: lose the database, delete one organisation by mistake, lose the whole region.

5. Repeat the practice every 3 months, on a calendar date.

**Done when**

- [ ] The database was restored within 1 hour with at most 5 minutes of data lost. The time is written down.

- [ ] One organisation’s data was restored without touching the others.

## S5-T08 · Security review

**Steps**

1. Draw the system and list what could go wrong at each connection. Give each risk an owner.

2. Check against OWASP ASVS level 2 and the OWASP lists for LLM and agent applications. 3. CI: code scanning (Semgrep), known weaknesses in packages (OSV-Scanner), container scanning, and a running-app scan (ZAP) every week.

4. Ask a fresh AI session to attack staging for one day. Then pay a professional tester. The first does not replace the second.

5. Check these by hand: access between organisations, file links, password reset, invitations, webhook addresses, server-side requests to internal addresses, exported CSV files.

6. Publish security.txt with a contact address.

7. Update critical holes within 48 hours. Next.js alone had several security releases in 2026.

**Done when**

- [ ] No critical or high finding is open, and the tester has confirmed the fixes.

## S5-T09 · Privacy and India’s DPDP Act

**Why.** The main duties begin on **13 May 2027** . This task prepares the product. A lawyer must confirm that it is enough.

**Steps**

1. Make a data list: what you collect, why, where it goes, who can see it, when it is deleted. Include the AI providers, SES, Meta and Razorpay.

2. Write notices in plain English and Hindi. Ask the lawyer which other languages are needed.

3. Decide in contracts who is responsible for what: usually the organiser decides why data is collected, and you process it for them.

4. Delete automatically: for example, attendee details 12 months after the event, AI traces after 30 days, ID documents as soon as they are checked.

5. Build real deletion. It must reach the database, files, search index, traces and suppliers, and it must keep what tax law requires.

6. Prepare for a breach: who decides, who writes, templates. The rules require a report to the Data Protection Board within 72 hours.

7. Choose AI provider settings that do not train on your data. Keep proof of the setting.

8. Collect less. If a field is not used, do not ask for it.

**Done when**

- [ ] A test person asks for their data and then for deletion. Both work, and a search finds nothing left except the listed legal records.

- [ ] A breach exercise is completed in under 72 hours.

- [ ] The lawyer has given written comments, and they are resolved.

## S5-T10 · Plans, billing and support

**Steps**

1. Start with three simple plans: Free (one small event), Pro (per event or per month), Organisation. Set prices after the pilot, from real costs.

2. Measure use: registrations, messages, AI runs, storage. Show it to the customer before they reach a limit.

3. At a limit, never stop a live event. Continue, inform, and settle later.

4. Take subscriptions through Razorpay, with GST invoices checked by the accountant.

5. Support staff need the customer’s permission to enter an account. Access is limited in time and recorded in the customer’s audit log.

6. Write help articles for the ten most common tasks. Add in-app help that uses the S3-T10 agent with your own documents.

7. Prepare terms, a privacy policy, a refund policy and a data-processing agreement with the lawyer.

**Done when**

- [ ] Upgrade, downgrade, failed payment and cancellation are tested.

□ A customer can export all their data and leave.

## S5-T11 · Drills and written steps

**Steps**

1. Write one page each for: AI provider down, database slow, messages stuck, payment provider down, wrong message sent, suspected break-in, lost scanner, whole site down.

2. Each page says how to notice, what to do first, whom to tell, and how to confirm it is fixed.

3. Practise four of them with someone who did not write them.

4. After any real problem, write down what happened, without blame, and one change that prevents it.

**Done when**

- [ ] In a drill, someone else follows the page and solves the problem without asking you.

## S5-T12 · Go live in steps

|Step|Size|Go on when|
|---|---|---|
|1. Your own event|up to 100 people|No critical problem; organiser would use it again|
|2. Three friendly<br>organisers|up to 500 each|Under 1 support question for each 50 attendees; goals met|
|3. Paid pilot|up to 2,000|Money totals match to the paisa; first renewals|
|4. Open sign-up|up to the targets||

**For each step**

1. Be present on the event day. Have a paper copy of the schedule and the attendee list.

2. Keep the stop switch owner and a second person reachable.

3. Ask organisers one week later what they still did by hand.

**Done when**

- [ ] Steps 1 to 3 are finished, with numbers written down.

## Gate 5: ready for customers

- [ ] **Reliable:** goals met for 30 days in a row. Restore and failover practised.

- [ ] **Scalable:** the load report meets every target, and the next limit is known.

- [ ] **Trustworthy:** professional security test closed, privacy reviewed, every action recorded, and nothing sent without approval.

- [ ] **Honest:** the website claims only what the tests show.

## After launch

Choose the next features from what customers do, not from what is new. Every 3 months: test new models on your own cases, repeat the restore, remove one thing nobody uses, and update 02-tech-choices.md.
