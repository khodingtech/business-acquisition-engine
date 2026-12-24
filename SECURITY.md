# Trust boundary

Use one trusted OS account and one loopback process. The first caller can register the owner. Argon2 hashes the password. Only a digest of the random bearer token persists. Login replaces existing access and sessions expire after eight hours. Six failed attempts within one minute throttle further login attempts in this process. Same-origin requests only. SQL values use bound parameters.

Never expose the port. Database files, exported PDFs and backups are plaintext. Use Windows folder permissions and disk encryption. No owner password recovery, remote access or independent penetration review. Keep secrets out of notes, website paths, uploads and issue reports. Report security problems privately to the owner.

## 0.1.1 dependency review

[CVE record](https://www.cve.org/CVERecord?id=CVE-2026-137940) lists Pillow below 13.1.0. [GitHub](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) lists versions through 13.0.0 with no patched version. [OSV](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) maps the same ID. [PyPI](https://pypi.org/pypi/pillow/13.0.0/json) flags 13.0.0. At review the latest published release was 13.0.0. A uv targeted upgrade dry run found no update.

The complete installed reverse chain is khoding → ReportLab 5.2.0 → Pillow 13.0.0. ReportLab metadata requires pillow>=13.0.0. Removing it breaks supported dependency resolution. Dropping ReportLab would require replacing and revalidating the required PDF engine. No downgrade, exclusion or advisory suppression applied.

The crash requires integer ImageMath division or modulo on particular pixel values. Neither project nor installed ReportLab code referenced ImageMath during review. Documents render escaped text, no upload is decoded as an image, and the PDF test rejects unexpected image reads. Do not introduce image processing without reassessment. An affected library remains installed. Before production recheck PyPI, upgrade to a compatible fixed release, run pip-audit and regression tests, or obtain explicit founder risk acceptance if still unresolved. Development approval does not cover production.

## Discovery boundaries

Only configure endpoints with explicit permission. Use stable public HTTPS URLs with no embedded secrets. DNS addresses are checked again at execution, pinned to a public IPv4 address with the original TLS hostname, with redirects disabled. Feed responses must be uncompressed CSV or JSON within the size cap. Never put private contact information or token-bearing URLs into source labels or permission notes. A supplier can change its data after registration. Review imported information before any use. Exported spreadsheets remain confidential even with formula escaping.

## 0.3.0 advisory and PDF decision

A fresh pip-audit of the locked environment still reported Pillow 13.0.0, CVE-2026-137940. The PyPI release metadata lists GHSA-rr9w-vmjp-9cg9 with no fix version. A targeted uv resolution found no newer compatible release. npm audit reported zero known issues. The new reports consume escaped text. Image checks inspect HTTP status and media type without Pillow decoding. Mobile measurement strips resource URLs and does not call ImageMath.

Reviewed release metadata and licences on PyPI before retaining [ReportLab 5.2.0](https://pypi.org/project/reportlab/5.2.0/) (BSD, Pillow >=13). [fpdf2 2.9.0](https://pypi.org/project/fpdf2/2.9.0/) (LGPL-3.0-only) and [WeasyPrint 70.0](https://pypi.org/project/weasyprint/70.0/) (BSD) both require Pillow. [pydyf 0.13.0](https://pypi.org/project/pydyf/0.13.0/) (BSD) lists Pillow only for tests. Its low-level PDF writer does not provide the current paragraph, style, wrapping and pagination layer. [pypdf 7.4.2](https://pypi.org/project/pypdf/7.4.2/) (BSD-3-Clause) also lacks a direct replacement for that layout layer. No alternative was installed or certified secure. Replacing the renderer requires separate output-parity and security testing. The advisory remains visible and requires a fix or explicit founder acceptance before production.

## Audit reader and browser

Only use permitted sites. The standard-port reader validates DNS and pins a public IPv4 address on every network request, maintaining Host, TLS hostname and normal trust verification. No query strings, userinfo, non-HTTP schemes, automatic redirect following, cross-host redirects or HTTPS downgrades. HTTP registrations can also check same-host HTTPS. A redirect chain is limited to three hops. Reads are serial. One audit allows at most twelve requests, one link level and zero to three links and images each (two by default). No logins, form posts, CAPTCHA solving or probing.

The reader checks robots.txt per origin. A missing policy (404/410) permits sampling subject to prior consent. Unsupported wildcard exclusions and unusable policy responses stop that branch. Standard library policy parsing is intentionally conservative but cannot interpret platform terms. Use the stricter operator or site limit, and do not queue when required restrictions cannot be represented. Default spacing is one second, configurable to ten. No new read after 401, 403, 429 or 503 in the same audit. Network operations use five-second timeouts, 512000 bytes per uncompressed 200 response and a ten-second elapsed transfer check. The start of each request checks a 60-second budget. Blocking DNS and in-flight work may extend elapsed time.

Optional mobile rendering uses one disposable subprocess and sandboxed browser, offline context, blocked routes, disabled page JavaScript, restrictive content policy and sanitised DOM. Limits are 180000 input bytes, 2000 elements, a 20-second supervisory timer and 768 MiB sampled process-tree RSS threshold. Sampling is not an OS hard memory cap. Over-budget or unavailable browsers yield failed evidence and no automatic negative recommendation. The browser sandbox must be available.

## Day 4 development review

The same authenticated local owner controls configuration, reviews, commercial exports and pricing. The API records rule changes, catalogue versions, decisions, exports and signed outcomes locally. Do not use shared accounts. The commercial workspace creates no new external connections or image processing paths. The dependency audit still flags CVE-2026-137940 through ReportLab and Pillow 13.0.0. No fix identified in the checked compatible releases. No suppression, downgrade or new dependency. Production security approval remains outstanding.

## Day 5 · Employee security boundary

Run one local instance under a trusted OS account. Anyone with filesystem access to the database or backups can bypass application permissions. Remote multi-user access needs a separate design for hosting, authentication, transport security, operations and privacy. Never expose this server or share a tunnel.

Owner ID 1 remains separate from editable employees. Only the owner manages staff, role permissions, custom stages, erasure and suppression release. Employee sessions cannot call the legacy owner-only API. The sales router authenticates and checks permissions inside its database transaction. Employee passwords use Argon2. Activation and owner-assisted reset require a private temporary password and first-login replacement. Changing account settings or grants revokes affected sessions. There is one active token per account. Password changes and logout revoke it. Snapshot copies remove session tokens. No external invitations or automated recovery emails.

| Role | Default scope and capabilities |
|---|---|
| Owner | All workspaces and security settings |
| Administrator | All CRM records, assignments, tasks, approvals, onboarding, reporting |
| Sales | Assigned records, selling, contacts, activities, offers and tasks |
| Researcher | Assigned research, contacts and tasks |
| Finance | All CRM records, prices, approval, financial data and sales reports |
| Observer | Assigned read-only summaries |

The all grant expands business visibility. Assigned opportunities and managed clients are otherwise scoped to the employee. Task assignment grants access to the assigned work item independently of business access. Use non-sensitive task titles. The assign grant enables delegation. Reports require all, finance and reports. Prices exposes commercial terms. Approve permits decisions. Onboard permits conversion with sell and permits client administration. Only grant compatible combinations. The owner is responsible for role design and independent review of documentary evidence. The application cannot verify the authenticity of an acceptance reference.

Day 5 pip-audit flagged Pillow 13.0.0 CVE-2026-137940. Targeted uv dry run found no lockfile change. npm audit found zero known issues. Production security acceptance remains open.

## Day 6 · Documents

Repeated the installed Python dependency audit and checked [PyPI](https://pypi.org/pypi/pillow/13.0.0/json) and [GitHub advisory GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). Pillow 13.0.0 is still flagged for CVE-2026-137940 with no fixed version listed. A targeted uv dry run made no lock change. npm audit reported zero known issues. No security exception has been granted.

The earlier PDF paths escape text. Studio uses literal canvas strings and bounded drawing primitives. Only a base64-encoded, uncompressed 24-bit BMP with BITMAPINFOHEADER and exact pixel payload up to 96 by 64 is accepted. File paths, remote URLs, SVG, embedded scripts and general image decoders are unnecessary. The renderer draws validated colour spans and never calls Pillow for uploads. Studio HTML escapes literal content and forbids external resources. Templates are data, never executable expressions. Limits include 16,000 body characters, 400 input lines, 40 quotation rows and a 40-page PDF ceiling. A single rendering slot and a transaction keep generation serial. Numeric IDs determine filenames.

Studio requires pricing plus sales or approval grants and current business access. Writing requires sales. Approval requires the assigned reviewer and approval privileges. Communication access also requires sales. Only the owner configures branding and guidance. Prior editions are immutable and superseded on edit. The checksum detects snapshot corruption, not malicious modification by a database administrator. Keep the SQLite file and all exports on encrypted storage with restricted OS access. There is no secret store for bank details. Never use form fields for confidential financial credentials.
