# Stage 1: Rescue

**Goal.** Today’s app keeps working after 14 January 2027, stops losing data, stops acting on the wrong people, and has tests. No new features and no redesign.

**You start with** v1 at commit 2f39f0d. **You end with** the same screens, now safe to demo.

**Rule for this stage.** Fix bugs in place in backend/ and frontend/. Do not move folders, because Render and Netlify point at them.

**Order.** T01 and T02 first, because of the date. Then T03. The rest can follow in any order, but T12 is last.

## S1-T01 · Make it start, and add a safety net

**Fixes** B02, part of B27.

**Why.** Every later task needs an app that starts and a test that can fail.

**Steps**

1. Tag the current state: git tag v1-hackathon.

2. In backend/main.py, delete the public app.mount("/uploads", ...) line. No screen uses it, and it would publish uploaded participant files. Search the frontend for /uploads first to confirm.

3. Set up uv in backend/: create pyproject.toml from requirements.txt, then commit uv.lock. Keep requirements.txt for Render by exporting it from the lock with hashes.

4. Add backend/tests/ with a TestClient fixture. Replace the database with a throwaway MongoDB container. Replace the model with a fake that returns text you choose. No test may reach the internet.

5. Write one test that starts the app and gets 200 from /.

6. Write one failing test for each of B03, B05, B06, B07, B09, B15, B22 and B23. (B14 is in the browser only; confirm it by hand.) Mark each with xfail(strict=True) and its bug ID. A strict xfail turns red once the bug is fixed, which reminds you to remove the mark.

7. Add a GitHub Actions workflow: lint, tests, frontend build. Pin every action to a full commit hash.

**Done when**

- [ ] A fresh clone starts with the commands in the README.

- [ ] uv run pytest -q runs with no API key and, once the container image is downloaded, no internet.

- [ ] Each listed bug has a strict xfail test. If a bug cannot be reproduced, the task report says so and 00-bugs-in-v1.md is corrected.

- [ ] CI is green on the pull request.

## S1-T02 · Replace GPT-4o before 14 January 2027

Fixes B01. Copy from reference/llm.py.

**Why.** OpenAI’s named replacement is gpt-6-luna. Changing only the name is not enough. By default this model thinks before it answers, and in that mode it rejects the temperature setting your code sends. With reasoning_effort="none" it accepts it.

**Steps**

1. Before changing anything, save today’s behaviour while GPT-4o still works. Run 25 real inputs through the current app and store the inputs and outputs in backend/tests/golden/: 8 chat commands, 5 schedules in plain English, 5 participant lists, 4 posts, 3 Q&A questions. Use invented names and example.com addresses.

2. Add backend/llm.py. Replace all 17 uses. Afterwards grep -rn "gpt-4o" backend --include=*.py must find nothing.

3. Delete the old model and temperature arguments from create_llm in email_agent.py.

4. Add a test that fails if any file other than llm.py contains a model name.

5. Run the 25 inputs on the new model and compare side by side. Check: valid JSON every time, same agents chosen, same sessions named, no invented facts.

6. If something got worse, fix the prompt first. If that fails, set LLM_FAST=gpt-6.1-terra and record why.

7. Set the variables on Render. Deploy. Send one chat message and one email draft to a test address.

**Done when**

- [ ] No GPT-4o name is left in the code or on the server.

- [ ] A table of the 25 comparisons is in the pull request, with every difference explained.

- [ ] Changing LLM_FAST changes the model with no code edit.

- [ ] The deployed app answered one real message on the new model.

**Do not** switch to another framework or rewrite prompts in this task.

## S1-T03 · Lock the door

**Fixes** B04, B05.

**Why.** The API is public. Proper accounts come in Stage 2. Until then, one shared password is far better than nothing.

**Steps**

1. Add the setting ADMIN_TOKEN: at least 32 random characters. The app refuses to start without it when ENV=production.

2. Require Authorization: Bearer <token> on every route except / and /healthz. Compare with secrets.compare_digest. Protect the WebSocket too: the client sends the token as its first message, and the server closes the connection if it is missing or wrong within 5 seconds. Do not put the token in the web address, because addresses end up in logs.

3. Add a small sign-in screen that asks for the token and keeps it in sessionStorage. On 401, return to that screen.

4. Set CORS to a list from the environment. Turn off allow_credentials.

5. In /api/email, stop writing the upload to disk under its own name. Read it into memory with a 5 MB limit, or use a random temporary name. Accept .csv and .xlsx only, and check the content as well as the extension.

6. Turn off /docs and /openapi.json in production.

7. Add a simple limit of 20 AI requests a minute.

**Done when**

- [ ] A test walks through app.routes and proves every route except the two listed returns 401 without a token. A route added later is covered automatically.

- [ ] Uploading a file named ../../main.py does not create, change or delete any file.

- [ ] A request from an unlisted website is refused by CORS.

- [ ] You have changed the Gmail app password if the old server was ever public.

## S1-T04 · Stop losing data

**Fixes** B03, B22, B23.

**Steps**

1. In /api/setup/context, update only the fields the form sent, with $set. Never replace the document. Use replace_one only to create a new event.

2. If a parse step fails, keep the old data and return a clear warning. Do not return “ok”.

3. Rename hashtag_list to hashtags in SetupPage.jsx.

4. Return description, target_audience, email_template and key_speakers from /api/events/ active.

5. Read event dates from dates.start and dates.end in the chat code.

6. Remove the 4,000-character cut. If the text is too long for one request, split it between lines, parse each part and join them. Then compare counts: if the input has 120 lines and 97 sessions came back, say so.

7. If two events have the same name, do not let one overwrite the other. Ask the user to confirm.

**Done when**

- [ ] A test creates an event with a budget, an expense and chat history, saves Settings, and finds all three unchanged.

- [ ] Every field on the Settings page survives save and reload.

- [ ] A 120-session text import returns 120 sessions, or a message naming what was not read.

**S1-T05 · Never act on the wrong session or the wrong people Fixes** B06, B07, B18.

**Why.** These are the most dangerous bugs in the app, because the result looks normal.

**Steps**

1. Write one function find_session(schedule, id, name). An exact ID wins. Otherwise use an exact name, ignoring capitals. Otherwise a partial name, but only if it matches exactly one session. A blank name matches nothing.

2. For no match or several matches, change nothing and ask: “I found 2 sessions called Workshop: 10:00 in Room 101 and 14:00 in Hall A. Which one?”

3. Use it for delays and cancellations. The success message is written only after the database confirms a change.

4. Write one function resolve_audience(...). It returns a list, or an error. An empty role gives an error: “No judges are registered”. Everyone is chosen only when the plan clearly says everyone.

5. Read filter_event_id and email only the people in that session.

6. Show the number of recipients and the first five names before approval.

**Done when**

- [ ] Tests cover a blank name, an unknown name, two matches, a right ID with a blank name, an empty role, and a session filter.

- [ ] Searching the code finds no other place that falls back to ["all"].

## S1-T06 · Fix the schedule

**Fixes** B09, B14, B15, B24. **Copy from** reference/conflicts.py.

**Steps**

1. Replace the conflict checker with the day-aware one. Use it in /api/schedule/parse as well, where a second copy of the logic exists.

2. Show rows that could not be read. Do not skip them silently.

3. Save edits, additions, deletions and cancellations from the Scheduler page. Add one endpoint for each. Show the change on screen only after the server confirms it.

4. When a delay is reported, show the new times first. Apply them after the organiser confirms, then record the change.

5. Handle times past midnight: a session that ends at 00:30 belongs to the next day.

6. A cancelled session no longer causes conflicts.

**Done when**

- [ ] The sample schedule reports exactly 3 conflicts: E002 with E003 (room), E008 with E009 (speaker), E014 with E015 (speaker).

- [ ] Edit, cancel, delete, refresh: every change is still there.

- [ ] A delay across midnight never shows “24:30”.

## S1-T07 · Honest email sending

Fixes B10, B11.

**Steps**

1. Draft emails in one place only. If the plan includes both a delay and an email, produce one draft per person that covers both.

2. Give every batch an ID and store it before showing it. Approval sends the **batch ID** , not the email text, so the browser cannot change what was approved.

3. For each recipient store a state: pending, attempting, sent, failed or unknown. Save after each email.

4. If one address fails, continue with the rest.

5. “Send again” picks only failed ones. unknown needs a person to decide.

6. Approving the same batch twice does nothing the second time.

7. Give /api/email/send the same treatment, or remove it and use one route.

8. Show the true result: sent, failed, and why.

**Done when**

- [ ] With a fake mail server that fails on the third of five people, four are sent, one shows the error, and retry sends exactly one.

- [ ] Two approvals at the same moment send one email per person.

- [ ] History shows “Sent” with the time, and it survives a restart.

## S1-T08 · Q&A that knows the event

**Fixes** B08.

**Steps**

1. The page sends only the question and the event ID. The server loads the schedule, rooms and venue itself.

2. Do not put participants, emails, the Wi-Fi password or the budget into this prompt. Attendees will use this bot.

3. Write 20 questions with known answers from the sample data, including 6 that cannot be answered and 2 that ask for private data.

4. The bot shows which session an answer came from.

**Done when**

- [ ] “What time is the keynote?” returns 09:00 in Hall A.

- [ ] At least 18 of 20 are right. All 6 unanswerable ones get “I don’t have that information”. Both private ones are refused.

## S1-T09 · Remove the fake posting

**Fixes** B12.

**Why.** One organiser who believes a post is live, when it is not, will never trust the product again.

**Steps**

1. Delete the random metrics, the “Posted to…” text and the “LIVE” labels from SwarmPage.jsx and ContentPage.jsx.

2. Delete the code that approves a post when it appears on screen. Approval needs a click.

3. Show drafts as drafts, with a Copy button and a link that opens the network’s own website.

4. Show a character count and warn when a post is over the network’s limit.

**Done when**

□ Math.random no longer appears in frontend/src, except to create element IDs.

□ A new post stays “Draft” until someone clicks Approve.

## S1-T10 · Stop freezing, and send less to the model

**Fixes** B16, B17.

**Steps**

1. Use await llm.ainvoke(...) in every async route and make the agent functions async. Do the same for sending mail: run it in a thread or use an async library.

2. Remove the per-person schedule map from the chat prompt. Send counts instead: “142 participants, 12 mentors, 3 judges”, plus the session list with IDs. The server works out who is affected.

3. Draft one message per role with placeholders such as {name} and {my_sessions}. Fill them in with code. That is about five AI calls in place of one for each person.

4. Check every filled message: no { or } left over.

5. If AI is needed per person, run at most 5 at a time.

6. Set a 60-second limit on AI calls, and show a clear message when it is reached.

**Done when**

□ A test starts a 3-second fake AI call and, meanwhile, /healthz answers in under 200 ms.

- [ ] With 500 people, the chat prompt is under 8,000 tokens.

- [ ] Drafting for 500 people makes at most 6 AI calls.

## S1-T11 · Finish the chat

**Fixes** B13, B19.

**Steps**

1. Run the budget and logistics agents when the plan asks for them, and show their results.

2. Replay past assistant messages as assistant messages, not system messages.

3. If the plan names an agent that does not exist, say so.

4. Fill in logistics_summary with real counts. It is always zero today.

**Done when**

- [ ] “Are we over budget?” returns the real total from the database.

□ A test proves only the first message in a request has the system role.

## S1-T12 · Clean up

**Fixes** B25, rest of B27.

**Steps**

1. Delete debug-f612a6.log, uvicorn.log, models.txt, the seven old backend/test_*.py files, the unused components/ContentAgent.jsx, EmailAgent.jsx and SchedulerAgent.jsx, and the debug-log code in the agents. Add *.log to .gitignore.

2. Build CSV files with a real CSV writer in both Python and the browser. If a cell starts with =, +, - or @, put a single quote in front.

3. Correct the README so it describes what the app does today.

4. Turn on secret scanning and Dependabot in GitHub, with a 7-day waiting period for new versions.

5. Protect main: a pull request and green CI are required.

**Done when**

- [ ] A participant called Rao, Priya and one called =1+1 survive export and import unchanged.

□ No strict xfail tests remain from S1-T01.

## Gate 1: do not start Stage 2 until all are true

- [ ] It is running on a supported model, and GPT-4o is gone.

- [ ] Every bug marked “Fixed by S1” has a passing test.

- [ ] A person who has never seen the app completes the README demo without help.

- [ ] You restored a MongoDB backup into an empty database and the app worked. You need that backup in S2-T11.

- [ ] A second AI session reviewed the whole stage and its serious findings are fixed.

**If something goes wrong:** deploy the tag v1-hackathon with only the S1-T02 change on top.
