# SQLite operations

Alembic revision 001 defines owner, business, activity, job, document and payment. The business identity combines normalised name and location. Business IDs connect the history, queue and documents. Payments reference invoices. Amounts use integer cents. SQLite uses WAL and five seconds of lock waiting. Timestamps use UTC, schedules use epoch seconds.

Stop the app before restoration. These commands use the default path. Choose unused destinations. Never overwrite the active database.

~~~powershell
.\.venv\Scripts\python.exe scripts/snapshot.py data/local.db data/backup.db
.\.venv\Scripts\python.exe scripts/snapshot.py data/backup.db data/restored.db
$env:KH_DB = 'data/restored.db'
.\scripts\start.ps1
~~~

Wait for Verified after each copy. The SQLite backup API copies committed records, clears the session and checks integrity and foreign keys. Only restore trusted files. Check records after signing in. Remove-Item Env:KH_DB in PowerShell switches future launches back to the original. Backups contain confidential information. Protect with OS encryption and restrict folder access.

Revision 002 adds town, municipality, province, review dates, source observations, feeds and import history. Existing records keep their original IDs and timestamps. Alembic runs in a SQLite write transaction. Stop the app before backup. After an upgrade revert only by opening a pre-upgrade copy with the corresponding prior code. No destructive downgrade is supplied.

Revision 003 creates audit, observation, opportunity, audit_event, peer and audit_config. One partial unique index prevents overlapping audits for the same business. Outcomes and scores retain versioned snapshots of settings through the parent audit. Existing Website activity entries remain intact without backfilling invented findings. Erasing an eligible business cascades to its audit history, observations, approvals and peer links. Back up before migration and use the corresponding code version with an older backup.

Revision 004 adds scoring_rule, service, lead_review, lead_snapshot, lead_dirty, service_match, package_version, commercial_event, segment and briefing. It adds repeat_daily and acknowledged to job. Existing records are marked for first calculation. Configuration seeds only weights and catalogue definitions. Changing evidence invalidates derived data. Unique current matches and job-linked briefings limit replay. Package versions preserve original inputs, service prices, decision references and estimates. Monetary inputs use decimal strings and calculated fees use integer cents. Restore a pre-upgrade backup to a separate path with the previous application to roll back.

## Upgrading 004 to 005

Stop the server and make a verified backup to a new file before startup. The PowerShell example above also works with 004. The new version of snapshot.py clears employee sessions when present. Start the upgrade against the restored copy first. Check stage totals, prior documents and the owner's login. Change KH_DB back only after verifying the copy. Do not open an upgraded database in the previous application.

005 preserves the original owner credentials, stage, activity and Day 3 opportunity tables. Employee 1 refers to the existing owner. The new sales_opportunity row reuses the business key. Existing rows start assigned to the owner with the most recent recorded stage time or business creation as fallback. Inserts create a linked row automatically. No historic acceptance, sales events, client agreements or invoices are inferred. A historic Closed won or Active client stage may lack a new client record.

employee and grant_role control local sessions and capabilities. pipeline lists configured stages. sales_event stores actions, stage history and decision references. channel and suppression track business contact permissions. work links to existing jobs and supports dependency and recurrence keys. offer stores immutable term fields and current decision state. client uniquely associates a business with its accepted offer. Task rows represent the onboarding checklist. Accepted business records and clients are protected from bulk erasure. Use a separate pre-upgrade copy for rollback.

## Revision 006 · Studio

Stop the server and follow the verified copy procedure above before upgrading. A restored 005 file can be started with the new application to apply 006. The existing document table retains numbers and business links. Original files remain accessible through Businesses. No retrospective approvals are inferred. studio stores status, original author, assigned reviewer, archive flag, review date and current version. edition stores immutable numbered content, line items, branding, totals, author, timestamps and SHA-256 checksum. doc_action is the decision history. studio_setting holds public company details and internal guidance. preparation maps jobs to draft requests and results.

Back up the entire database using scripts/snapshot.py. This includes Studio documents, assets, history and work. Exports are generated on demand and independent copies outside the database require separate retention and access controls. After restoring, sign in, verify the same document number and version, then check the Vault preview and export. A checksum verifies stored snapshot bytes, not the binary identity of regenerated PDFs or the authenticity of approvals. Never downgrade a migrated file in place.
