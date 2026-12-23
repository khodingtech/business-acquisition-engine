# First workflow

1. Create the local account with your agency name and a unique long password. Refreshing clears the browser token.
2. In Businesses, preview manual entry or upload a UTF-8 CSV with header name,location,industry,contact,url,source. JSON uses an array of objects with string fields. Only name is required. Supply town and province in location and include a full public URL without query parameters. Use business contact channels only. Review duplicate labels before saving ready rows. Correct errors in the source file.
3. Search for a business, open it, and update its stage, contact or notes. Only audit websites for which permission and site terms allow this request. Inspect Website entries in Activity. A link or metadata observation describes the returned HTML at that time.
4. Enter your 0–100 ratings with reasoning. Blank ratings become unknown. Scoring weights are digital 30, fit 25, commercial 20, contact 15 and region 10. Each observed service issue contributes 50 digital points up to 100. A supplied contact gives 100 contact points without verifying reachability. Available weights are renormalised. Coverage is their sum. Read score entries as relative prioritisation only. The directory sorts by latest score. Missing evidence can produce low-coverage high scores.
5. Choose a document type. Edit the content before saving. Fill scope, delivery, terms and expiry. Confirm evidence remains current. Enter amounts with a decimal point. Each save creates another numbered record. Download from the business. Outreach remains a draft. No communication leaves the app.
6. Schedule a reminder or score run. Review Automations and refresh for results. Reminders appear in the business timeline on completion.
7. Approve invoices individually. In Finance, record payments already received using distinct references. Outstanding equals invoiced less recorded payments. Overview shows current stage counts and recorded receipts.

## Discovery operations in 0.2.0

Use one row per business. CSV header for all supported discovery fields follows.

~~~csv
name,location,industry,contact,url,source,town,municipality,province
~~~

Use strings in JSON. Name is required. Enter a full address or a specific location when business names overlap. A missing location falls back to town. Record only public business contact channels. Town and category suggestions accept additional values. Acornhoek, Bushbuckridge, Thulamahashe, Hoedspruit, Hazyview, Mbombela and Graskop provide initial municipality and province suggestions. Verify the preview and address. For a town correction clear stale province and municipality values or correct them at the same time.

Review the row results. Save ready records skips duplicates. Save and merge also adds sources and fills missing fields without overwriting existing values. Within a batch the first nonempty value wins. Use the profile correction form for explicit changes. Updating a URL invalidates prior website scores until re-audited. Names linked to saved documents are protected.

Expand filters, enter exact geography or industry, then Search. Text search uses partial matches. Select page or tick specific rows to export CSV, classify, set a retention review date or erase. CSV export prefixes spreadsheet formula characters with an apostrophe. This may appear before international telephone numbers. Export is for review, not database restoration.

The discovery counters measure saved batches since revision 002, including manual registration. They do not subtract erased records. Merged rows and skipped duplicates are counted separately. Failed network jobs appear under Automations. Raw upload files are not stored.

## Business intelligence in 0.3.0

1. Confirm that the business has a public website, the owner permits the proposed sampling and the platform terms allow it. Avoid URLs with identifiers, tokens or private information. Use the business profile for an immediate static check. For progress, cancellation, scheduling or mobile measurement choose Intelligence → New audit or batch.
2. Search by name or location. Select one to ten sites. Leave start time blank for the next worker slot, or enter Johannesburg time. Confirm permission. Open an audit for its events and timeline. Times labelled UTC refer to stored timestamps. Refresh is automatic for active runs. A cancelled audit discards unfinished measurements.
3. Read evidence before acting. A verified field describes a response, tag, URL indicator or offline measurement only. Estimated fields infer potential functionality from markup. Unknown means insufficient evidence. Not applicable excludes an irrelevant check. Check failed records an unsuccessful operation. HTTP errors, blocked requests and missing public links do not establish business shortcomings.
4. Each group score is 100 times the sum of passing weights divided by observed pass/fail weights. No eligible evidence gives Unknown. Coverage counts the observed indicators among applicable indicators. Confidence averages a deterministic evidence grade of 100 for direct observations and 60 for estimates, excluding unknowns. These numbers have no statistical calibration. See Weighted checks for the input values. The existing lead score remains separate.
5. Change request limits, timeout retries, weights (1–10) and optional ZAR indicative prices before queuing. Snapshots preserve settings for older audits. Only verified failing rules create suggestions. Check each linked observation, effort and deliverable. Approval records an internal decision only. It does not contact anyone, approve a proposal or create an invoice.
6. Associate a business ID shown in the selection list. Review the source and time for each indicator before comparing. Prices must refer to the same product or service, currency and terms. Download CSV for evidence fields or PDF for a readable intelligence report. Protect exported copies as business records.
