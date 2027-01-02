# Stage 4: Product

**Goal.** Everything a real event needs, from the first sign-up to the thank-you email.

**You start with** Gate 2 passed and contract-v1 tagged. **You end with** v1 retired and a real, small event run on v2.

**Order.** T01, T02 and T03 first. Then three groups that can run side by side:

- **Tickets:** T04, T05, T06

- **Messages:** T07, T08, T09

- **People and operations:** T10, T11, T12, T13

T14 closes the stage. Everything ships behind a feature flag.

## What is included

|Must have for a real event|Should have|Could have later|
|---|---|---|
|Registration and tickets|Sponsors and vendors|Attendee matchmaking|
|Payments and refunds|Teams, submissions, judging|Printed badges|
|QR check-in without internet|Volunteers and shifts|Floor map|
|Email with delivery status|WhatsApp|Voice help desk|
|Schedule board|Certificates|Public API for customers|
|Approval inbox|Feedback surveys|White-label domains|
|Attendee schedule|Social publishing|Attendance forecast|

## S4-T01 · Design system and app frame

**Steps**

1. Choose colours, type and spacing as design tokens in Tailwind. Light and dark. Body text contrast at least 4.5 to 1.

2. Build the frame: organisation switcher, event switcher, side menu, command search, notifications, and an “AI is working” indicator. Every address contains the organisation and event, so links can be shared.

3. Build and document the shared states once: loading, empty, error, no permission, offline.

4. Set up next-intl with English and Hindi. No text is written directly in components. Dates, numbers and ₹ use the event’s locale.

5. Generate the API client from the contract. Pages never call fetch by hand.

6. Set strict security headers, including a Content Security Policy without unsafe-inline scripts.

**Done when**

□ Every shared component works with a keyboard alone and passes the axe checks.

- [ ] Pages work at 360 px wide and at 200% zoom.

- [ ] No sentence is missing in either language. CI checks this.

## S4-T02 · Create an event

**Steps**

1. A short setup: name, dates, place, type of event. Then the event exists, and everything else can wait.

2. Offer templates: hackathon, conference, college fest, workshop.

3. Show a checklist that follows the real state: rooms added, schedule published, tickets on sale.

4. Use the import screens from S2-T10.

5. Copy a past event, without its people.

**Done when**

- [ ] A new user creates an event with a schedule in under 10 minutes without help. Watch three real people do it.

## S4-T03 · Schedule board, approvals and chat

**Steps**

1. Schedule board: rooms across, time down. Drag to move and stretch to change length, with the same actions possible by keyboard. Clashes show at once. Drafts look different from published sessions.

2. Compare versions and restore one.

3. Approval inbox: one place for every waiting proposal. Show what will change, who is affected, who asked, the evidence and when it expires. For messages, show the real text and the real number of people.

4. Do not allow “approve all” across different kinds of action. Large sends ask the user to type the number of recipients.

5. Chat: use the live events from S3-T13. Show steps as they happen, then proposal cards. Chat and inbox show the same proposal and stay in step.

6. If the AI is off, the chat box is replaced by the matching form.

**Done when**

- [ ] The full delay story works in a browser test: type it, see the options, choose, approve, see the new schedule, see who was told.

- [ ] 150 sessions scroll and drag smoothly on an ordinary laptop.

## S4-T04 · Public event page and registration

**Steps**

1. A fast public page for each event: about, schedule, speakers, sponsors, FAQ, register. Add search-engine event data and share images.

2. A form builder with common field types, conditions such as “ask for a GitHub link if role is participant”, and file upload.

3. Several ticket types, limits, sale dates, promo codes, approval before confirming, and a waiting list that offers free places in order for a limited time.

4. Team registration: one person creates the team and invites the others.

5. Consent: separate, unticked boxes for event messages, marketing, and photos or sharing with sponsors. Store the exact wording, version and time.

6. Ask for age where the event needs it. In India’s privacy law a child is anyone under 18, and a parent’s verifiable consent is required. Ask your lawyer before accepting under-18s.

7. Protect the form with Cloudflare Turnstile and a rate limit. Confirm the email address

before a free ticket is issued.

**Done when**

- [ ] 200 people trying to take the last 50 tickets at once results in exactly 50 tickets.

- [ ] The page shows its main content within 2.5 seconds on a slow 4G phone.

- [ ] Withdrawing consent stops marketing at once.

## S4-T05 · Payments

**Copy from** reference/webhooks.py.

**Steps**

1. Write a small PaymentProvider interface, then the Razorpay version. Read their current documentation first.

2. The server calculates the price from the database. Never trust an amount from the browser.

3. Starting checkout holds the tickets for 10 minutes. If payment does not arrive, they return to sale.

4. The signed webhook decides whether an order is paid. The browser coming back only shows “Checking your payment”.

5. Check the signature on the raw body. Save the provider’s event ID with a unique key. Then answer quickly and do the work in a job.

6. Webhooks can come late, twice or in the wrong order. Handle all three.

7. Every hour, compare open orders with Razorpay and repair differences. Every day, compare totals and report any mismatch.

8. If money arrives after the hold ended and tickets are gone, refund automatically and explain by email.

9. Refunds are payment.refund proposals approved by finance.

10. Use Razorpay’s own payment form, so card details never reach your server.

11. Agree with a chartered accountant on who the seller is, GST, and what an invoice must show, before taking real money.

**Done when**

- [ ] Tests cover: paid, failed, webhook before browser, webhook sent 5 times, webhook never sent, wrong signature, changed amount, part refund, and full refund.

- [ ] The total in your database equals Razorpay’s test-mode report after 100 mixed orders.

## S4-T06 · QR tickets and check-in without internet

**Copy from** reference/tickets.py.

**Steps**

1. Issue a signed QR for each ticket. It contains IDs only. Show it on the web, in the email and as a wallet pass later.

2. Build the scanner as an installable web app. Before doors open it downloads the public key and a small list: ticket ID, first name, type, status. It does not download emails or phones.

3. Verify in the browser with Web Crypto’s Ed25519 support. Test on the real phones your volunteers will use, and add a library if one of them lacks it.

4. The result fills the screen with a colour, a word and a sound: OK, Already used, Wrong day, Cancelled, Not valid. Do not rely on colour alone.

5. Without internet, save scans on the phone and send them later. Each has its own ID, so

sending twice is safe.

6. Be honest about the limit: two phones that are both offline can each accept the same ticket. When they reconnect, show the double entry to the supervisor. For strict events, give each door its own part of the list.

7. Add search by name for people without a phone, and a manual entry with a reason.

8. Show a live count for each door and room.

9. A lost phone can be signed out remotely, and its saved data expires after 24 hours.

**Done when**

- [ ] In aeroplane mode, 500 different tickets scan correctly and all arrive once after reconnecting.

- [ ] A copied, edited or refunded ticket is refused.

- [ ] A volunteer with 2 minutes of training scans 20 people in a minute.

## S4-T07 · Email that arrives

**Steps**

1. Send through Amazon SES from your own domain. Set up SPF, DKIM and DMARC. Use one subdomain for event messages and another for marketing.

2. Send with the S2-T08 campaign job. Start slowly on a new domain and increase over two weeks.

3. Receive delivery, bounce and complaint notices. A hard bounce or complaint puts the address on the suppression list at once.

4. Add one-click unsubscribe to marketing email. Honour it immediately; Gmail expects it within 48 hours.

5. Build the message centre: audience, message, preview, test send, schedule, approve, live delivery status.

6. Pause a campaign automatically if more than 4% bounce or more than 0.1% complain.

7. The organiser’s address goes in “Reply-To”. Never put it in “From”, because that fails sender checks.

**Done when**

- [ ] A test email passes SPF, DKIM and DMARC in Gmail and Outlook.

- [ ] For any person, you can see each message, its state and the time.

- [ ] Someone who unsubscribes does not receive a campaign that was already scheduled.

## S4-T08 · WhatsApp

**Steps**

1. Use Meta’s Cloud API directly. Read the current terms, including those for AI providers.

2. Write templates for schedule change, reminder, ticket and certificate, in English and Hindi. Send them for Meta’s review.

3. Send only to people who agreed to WhatsApp. “STOP” ends it at once.

4. Replies within 24 hours can go to the Q&A agent. It answers only about this event, says it is automated, and offers a person.

5. Show the estimated cost before approval.

6. If WhatsApp fails for an important message, use email.

**Done when**

- [ ] A delay message reaches a test group on WhatsApp, with email for those without it, and nobody gets both.

- [ ] The bot declines a question that is not about the event.

## S4-T09 · Social publishing

**Steps**

1. Connect accounts with the network’s official sign-in. Encrypt the stored keys.

2. Build one adapter each for LinkedIn, Instagram and X, each with its own flag. Until a network approves your app, keep “Copy and open”.

3. Publish only through an approved social.publish proposal, at a chosen time.

4. Mark a post as published only after the network returns its ID. Link to the real post.

5. Show real numbers from the network, or show nothing.

6. X charges for each post, and much more if it has a link. Show the cost first.

**Done when**

- [ ] A post on a test account appears with a working link.

- [ ] An expired connection shows “Reconnect”, and nothing claims to be posted.

## S4-T10 · Hackathon: teams, projects, judging

**Why.** Few event tools do this well. It is where EL Swarm started and can be the reason people choose it.

**Steps**

1. Teams: create, invite, size limits, looking-for-team board.

2. Submissions: title, summary, repository, demo video, files. Drafts are allowed. A server clock enforces the deadline, and late entries need a reason.

3. Rubrics: criteria, weights, and a description of each score.

4. Assign judges automatically. At least 3 for each project, an even load, and none with a conflict of interest. The OR-Tools solver suits this.

5. Judges score on a phone, even with poor internet.

6. Some judges are stricter than others. Show the raw average and an adjusted score beside it, and explain the adjustment in plain words. With fewer than 5 projects for a judge, use raw scores only.

7. AI may summarise a project for a judge. It never gives a score or a ranking.

8. Lock the results, with two people confirming. Then publish feedback to teams.

**Done when**

□ 60 teams and 12 judges are assigned with no conflicts, and loads differ by at most 1.

- [ ] A score changed after locking is refused and recorded.

□ Results can be recalculated from raw scores and match.

## S4-T11 · Sponsors, vendors and spending

**Steps**

1. Sponsors: stages from first contact to paid, contacts, packages, and what you promised them, with due dates and proof such as a photo of the logo on stage.

2. Agents can draft outreach from public company information that the organiser provides. Each email is approved one by one. No mass cold email.

3. Vendors: quotes, comparison, purchase approval, delivery, invoice, payment status.

4. Match purchase, delivery and invoice. Highlight differences.

5. Give each sponsor a private page showing their benefits and their status.

**Done when**

□ A purchase over the remaining budget cannot be approved without a written reason.

□ A sponsor sees only their own page.

## S4-T12 · The event day

**Steps**

1. Live board: now, next, late, rooms, open issues, check-in count. Readable from 3 metres on a large screen.

2. Volunteers: shifts, swaps, check-in, tasks on their phone.

3. Speakers: a private page with time, room, slides upload, travel and needs.

4. Issues: report in 10 seconds with a photo and room. Severity, owner, timer, history.

5. Emergency message: a separate button, prepared texts, two people to confirm, no AI, all channels. This is a communication aid and never replaces calling 112.

6. A daily summary for the team, from the watch officer.

7. The board and the current schedule still open when the internet drops.

**Done when**

- [ ] Run a rehearsal with 10 people, 3 planned delays, one room failure and 5 minutes without internet. Write down everything that confused them and fix it.

## S4-T13 · The attendee’s side

**Steps**

1. One personal page, opened from a link in the email: ticket, my schedule, announcements, map, help.

2. Save sessions, get a warning for clashes, and receive changes. Offer a calendar feed that updates by itself.

3. Ask questions using the S3-T10 agent.

4. Certificates: create in bulk for people who attended, with a code that anyone can check on a public page.

5. Feedback: 3 questions at most after a session. AI groups the comments into themes and links each theme to the real comments.

6. “My data”: download it, correct it, withdraw consent, or ask for deletion.

**Done when**

- [ ] When a session moves, the attendee’s page and calendar show it within 15 minutes, and the page within seconds if open.

- [ ] A made-up certificate code is reported as not valid.

## S4-T14 · Retire v1

**Steps**

1. Copy the latest v1 data with the S2-T11 script and check the totals.

2. Make v1 read-only for two weeks and show a link to v2.

3. Then turn off the Render service, delete its keys, keep one encrypted backup with a deletion date, and remove backend/ and frontend/ from the repository.

4. Write the new README with real screenshots.

**Done when**

- [ ] No v1 address answers any more, and its OpenAI, MongoDB and Gmail keys no longer work.

## Gate 4

- [ ] The must-have column is complete and used in one real event of 30 to 100 people, free of charge.

- [ ] Every problem from that event is written down, and the serious ones are fixed.

- [ ] No fake data appears anywhere in the product.

- [ ] The main journeys have browser tests: register, pay, check in, delay, message, judge, certificate.
