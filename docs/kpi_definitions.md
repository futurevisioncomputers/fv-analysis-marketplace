# KPI definitions shared with the Looker Studio dashboard

The pipeline and the "FV Dashboard Data" sheet behind the Looker Studio report
count the same things. This page pins each definition once, so a number on the
dashboard and a number in an fv-analysis report can be compared.

## Measures

| Measure | fv-analysis metric | Definition | Dashboard tab / column |
|---|---|---|---|
| Enrolments | `record_count` on student-data | rows with a student-id | Admissions, `student_id` |
| Fees agreed | sum of `total_fee` | fees-data Total Fees | Fees, `total_fee` |
| Fees pending | `pending_fee` | sum of Amt Pending where > 0 | Fees, `pending` |
| Collection efficiency | `collection_efficiency` | paid / agreed | Fees, `paid` / `total_fee` |
| Default rate | `default_rate` | share of enrolments with pending > 0 | Fees, `fee_status`; export `fee_state` |
| Fees received in a period | sum of receipt `paid` | receipts dated in the period (month first) | Receipts, `amount` by `receipt_date` |
| Completion rate | `completion_rate` | share of timetable rows on Course_Completed, studying students included in the base | Learning_status, `status` |
| Not-coming rate | `not_coming_rate` | share of timetable rows on Not_Coming, same base | Learning_status, `status` |
| Certificates pending | `certificate_pending_rate` | certificate rows with no issue date | Certificates, `certificate_status` |
| Days to certificate | `certificate_issue_lag_days` | issue date − joining date (issue dates day first) | Certificates, `issue_date` |
| Enquiry to admission | `admission_conversion_rate` | share of enquiry rows flagged admitted | Enquiries, `status` = Joined |
| Call to visit | — (dashboard only) | call-tab enquiries whose phone reappears on the main form | Summary, "Call enquiries that came to visit" |
| Reviews taken | — (not computed) | certificate-data "Review Taken ?" | Certificates, `review_taken` — all No on 22 Dec 2026, so not yet worth a metric |

## Joins

Both sides join the same way: student-id between student-data, fees,
receipts and certificates; the form **Timestamp** (read in each sheet's own
day/month order) between the admission form, student-data and the timetable;
name + mobile where a tab has no Timestamp (Not_Coming, NOT TO ENTERTRAIN).

## Group lists

Decided Dec 22, 2026: the dashboard and the plugin both use the plugin's
groups. The export's `course_group` is one of the 8 course categories and its
`source` one of the 3 lead sources. The rules are in
`agents/canonical_maps.py` (`COURSE_CATEGORIES`, `_CATEGORY_ANCHORS`,
`_LEAD_SOURCE_RULES`).

| Field | Groups |
|---|---|
| Course (`course_group`) | Programming & Development · Design & Creative · Digital Marketing · Data & Analytics · Accounting & Finance · Office & Productivity · Foundational/School · Other |
| Lead source (`source`) | Online/Google/Social · Referral · Walk-in, and blank when the form says "Other" or "Unknown" |
| Learning status (`status`) | Studying · Completed · Not coming · Do not take back (the plugin's active · completed · not_coming · not_to_entertain, in the dashboard's words) |
