# Local automation

Use the business profile to schedule a one-time Reminder or Score. Time inputs use Africa/Johannesburg. APScheduler checks the SQLite queue every five seconds. One worker atomically claims a due PENDING row as RUNNING. A second transaction records both local activity and COMPLETED. On a crash before commit the entire second transaction rolls back. Startup requeues RUNNING rows. Requests carry a unique key, reused retries of the same key do not insert another job. A fresh key is a separate job.

Pending jobs can be cancelled. Task exceptions trigger two bounded retries with two and four second delays before FAILED. Review failed jobs and schedule a new one if appropriate. A persistent storage failure can require restarting after fixing disk access. Do not run multiple servers.

## Future adapter

An optional SALT adapter could accept execute(job_id, request_key, kind, payload) and return status, evidence and an external receipt. Require explicit approval for external effects. Reconcile an uncertain receipt by request key before retry. No such adapter, inbox access, message delivery or external worker is installed.

## Discovery

In Businesses expand Permitted public feeds. Supply a permitted HTTPS endpoint serving UTF-8 text/csv or application/json and document permission. No logins, API tokens, query strings, compressed content or redirects. Schedule one Johannesburg time per source. The app rechecks public IPv4 resolution and pins the network address. A source has at least 60 seconds between fetch attempts. Honour any stricter publisher limits yourself.

The job fetches outside the write transaction. Insertion, history and completion commit together. Crash recovery can repeat an idempotent GET. Network, permission and malformed file failures require manual review and a fresh schedule. Do not retry rate limits until the publisher permits it. Duplicate rows are skipped. No personal directories or outbound messages.

## Audits

One process-wide lock serialises website audits, including the optional Chromium worker. Scheduled runs use the persistent queue. Immediate profile audits run synchronously. Recovery converts interrupted immediate runs to queued work and requeues interrupted scheduled work. Restart may repeat permitted reads. Results, scores, recommendations and completion commit in one transaction. An active business cannot receive another audit until the first completes or is cancelled. Changed website registrations invalidate queued work.

Progress is a request-budget indicator, not a time prediction. Cancellation is cooperative between reads and at the final transaction. In-flight operations can finish before cleanup. Timeout retries on the initial queued request are configurable from zero to two, with 30 and 60 second delays. Failed secondary checks produce partial evidence. A completed queue item may point to a PARTIAL audit. Consult its execution log and findings.

## Lead refresh and briefing

Daily briefing schedules either job once or every day at the selected Johannesburg time. The same local queue commits the result, completion and next occurrence together. Missed days coalesce to one catch-up run followed by the next future occurrence. Cancellation of the pending occurrence stops recurrence. A terminal failure requires rescheduling. No messages are generated or delivered. An additional minute-based maintenance pass checks dirty and ageing lead snapshots. Manual profile review recalculates immediately. Score writes never enqueue another score.

## Sales tasks

A due work item has a persistent Task job. Completion of that job marks an internal reminder. Only an explicit operator action completes the task. A repeat creates one successor on completion, skipping missed intervals. Dependency completion is required to start or finish dependent work. Rescheduling replaces pending reminders. Consent restrictions and closure block linked follow-ups. Review and resume manually after restoring eligibility. Tasks do not send messages.

Use Daily briefing in Lead intelligence to schedule the existing Briefing job. Its owner-only archive also captures employee summaries and sales performance. Sales CRM → Briefing displays current scoped IDs including overdue items, stale open opportunities after 14 days without recorded CRM events, and renewals due within 30 days. Offer review tasks fall on the expiry date. Set proposal expiry tasks manually. Nothing runs while the server is offline. Restart requeues interrupted jobs and processes due work.

## Day 6 · Document jobs

New document accepts optional Johannesburg scheduling for automatic proposal, quotation and onboarding drafts. Requests use the persistent SQLite job queue and unique keys. On execution, author status, grants and opportunity assignment are checked again. Preparation, version insertion, result linkage and completion commit together. Interrupted work is requeued. Local failures use the existing finite retry policy. Check Automations as owner for failures. A scheduled draft uses the live inputs at execution.

Approval requests create one internal CRM review task per edition, due after 24 hours. A decision closes that reminder and replacement versions cancel obsolete reminders. Expiration uses Johannesburg end-of-day validity, a durable job and lazy status checks. An expired draft requires a new valid date. Schedule follow-up work separately in Sales CRM subject to consent restrictions. Export failures require an explicit retry. No jobs send, issue or accept documents. Offline work resumes only after startup.
