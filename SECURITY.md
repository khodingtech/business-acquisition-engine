# Trust boundary

Use one trusted OS account and one loopback process. The first caller can register the owner. Argon2 hashes the password. Only a digest of the random bearer token persists. Login replaces existing access and sessions expire after eight hours. Six failed attempts within one minute throttle further login attempts in this process. Same-origin requests only. SQL values use bound parameters.

Never expose the port. Database files, exported PDFs and backups are plaintext. Use Windows folder permissions and disk encryption. No password recovery, staff roles, remote access or independent penetration review. Keep secrets out of notes, website paths, uploads and issue reports. Report security problems privately to the owner.

## 0.1.1 dependency review

[CVE record](https://www.cve.org/CVERecord?id=CVE-2026-137940) lists Pillow below 13.1.0. [GitHub](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) lists versions through 13.0.0 with no patched version. [OSV](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) maps the same ID. [PyPI](https://pypi.org/pypi/pillow/13.0.0/json) flags 13.0.0. At review the latest published release was 13.0.0. A uv targeted upgrade dry run found no update.

The complete installed reverse chain is khoding → ReportLab 5.2.0 → Pillow 13.0.0. ReportLab metadata requires pillow>=13.0.0. Removing it breaks supported dependency resolution. Dropping ReportLab would require replacing and revalidating the required PDF engine. No downgrade, exclusion or advisory suppression applied.

The crash requires integer ImageMath division or modulo on particular pixel values. Neither project nor installed ReportLab code referenced ImageMath during review. Documents render escaped text, no upload is decoded as an image, and the PDF test rejects unexpected image reads. Do not introduce image processing without reassessment. An affected library remains installed. Before production recheck PyPI, upgrade to a compatible fixed release, run pip-audit and regression tests, or obtain explicit founder risk acceptance if still unresolved. Development approval does not cover production.

## Discovery boundaries

Only configure endpoints with explicit permission. Use stable public HTTPS URLs with no embedded secrets. DNS addresses are checked again at execution, pinned to a public IPv4 address with the original TLS hostname, with redirects disabled. Feed responses must be uncompressed CSV or JSON within the size cap. Never put private contact information or token-bearing URLs into source labels or permission notes. A supplier can change its data after registration. Review imported information before any use. Exported spreadsheets remain confidential even with formula escaping.
