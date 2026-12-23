# Local automation

Use the business profile to schedule a one-time Reminder or Score. Time inputs use Africa/Johannesburg. APScheduler checks the SQLite queue every five seconds. One worker atomically claims a due PENDING row as RUNNING. A second transaction records both local activity and COMPLETED. On a crash before commit the entire second transaction rolls back. Startup requeues RUNNING rows. Requests carry a unique key, reused retries of the same key do not insert another job. A fresh key is a separate job.

Pending jobs can be cancelled. Task exceptions trigger two bounded retries with two and four second delays before FAILED. Review failed jobs and schedule a new one if appropriate. A persistent storage failure can require restarting after fixing disk access. Do not run multiple servers.

## Future adapter

An optional SALT adapter could accept execute(job_id, request_key, kind, payload) and return status, evidence and an external receipt. Require explicit approval for external effects. Reconcile an uncertain receipt by request key before retry. No such adapter, inbox access, message delivery or external worker is installed.

## Discovery

In Businesses expand Permitted public feeds. Supply a permitted HTTPS endpoint serving UTF-8 text/csv or application/json and document permission. No logins, API tokens, query strings, compressed content or redirects. Schedule one Johannesburg time per source. The app rechecks public IPv4 resolution and pins the network address. A source has at least 60 seconds between fetch attempts. Honour any stricter publisher limits yourself.

The job fetches outside the write transaction. Insertion, history and completion commit together. Crash recovery can repeat an idempotent GET. Network, permission and malformed file failures require manual review and a fresh schedule. Do not retry rate limits until the publisher permits it. Duplicate rows are skipped. No personal directories or outbound messages.
