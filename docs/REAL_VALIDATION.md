# Founder-operated validation · Day 6

The checkout contained no verified business records or approved website URLs for this exercise. The following names were supplied by the founder. There was no authorised domain or permitted independent identity source available to the development session. No candidate was inserted into the operational database, audited, contacted, quoted or treated as a lead.

| Candidate | Identity | Website and audit permission | Findings, qualification, proposal and quotation |
|---|---|---|---|
| Raja Hardware, Acornhoek | Unknown | Unknown | Pending |
| JZ Motor Spares | Unknown | Unknown | Pending |
| Jeschix Automotive Engineering | Unknown | Unknown | Pending |

## Run locally without contacting anyone

1. From the repository root, after installation, use a fresh database for verification. Keep synthetic records out of this file.

~~~powershell
$env:KH_DB = "data\validation-$([guid]::NewGuid()).db"
.\scripts\start.ps1
~~~

2. Open http://127.0.0.1:8000 and create the owner. Review a permitted primary business source against an independent authorised reference. Confirm the exact trading identity, town, category and domain. Record source identifiers and observation dates. Resolve conflicting names or locations first. If identity cannot be verified, stop and retain Unknown outside the business register.
3. In Businesses check for duplicates and register only confirmed facts. Verify attribution in Sources and retention. Keep unsupported fields blank. Confirm that Sales CRM shows the same business ID.
4. Check the applicable site policy, permission and rate limits. Only queue a homepage audit in Intelligence where explicitly authorised. Do not guess domains or use search results as audit permission. Respect restrictions and leave unavailable checks unknown.
5. Compare each finding with its source and observation date. In Lead intelligence enter only supported assessments, review service matches and record limitations. Do not grant marketing consent or qualify solely to advance the exercise. Stop at research required if appropriate.
6. Build a package using actual approved agency prices. In Document Studio choose New document and select the business. Prepare a proposal and quotation from the saved package version. Check evidence, optional costs, discount, tax, dates and resource assumptions. Leave unknowns visible and keep drafts internal.
7. For founder review, record the business ID, source and date, permission basis, audit ID, qualification and reason, package version, both document numbers and revisions, reviewer and outstanding questions. Do not mark delivery, acceptance, invoice or payment. Stop the server. Open a new PowerShell window to resume normal startup.
