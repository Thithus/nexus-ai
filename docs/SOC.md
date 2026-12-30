# SOC workspace

Use only your own records or samples you have permission to review. The workspace works offline. The practice cases use fictional events. The assigned priority is a teaching aid and can differ from a real organization's policy.

## First exercise

1. Select SOC workspace > Practice cases. Read Case A in UTC. Compare the account, source and logon type across the rows.
2. Estimate Low, Medium or High and click Check my assessment. Review the finding and record numbers. High means prioritize investigation. It does not establish that anyone gained unauthorized access.
3. Choose a classification. In Analyst notes, record what you observed, an alternative explanation, what you would verify and who should follow up.
4. Export report saves a text file. Draft support ticket fills the existing IT support form with up to 15 findings. Review the text and click Create ticket to save it in SQLite. Medium and Unrated map to Normal ticket priority. Practice reports are labeled synthetic. Do not publish real event details.
5. Try cases B through D or import SOC-practice.csv. Clear review removes the current SOC view. Separate ticket drafts, saved tickets, files and backups remain.

## Scope and logic

Each review uses one computer and up to 200 matching records. The timeline sorts by UTC, then record number. Filtering the timeline leaves findings and exports unchanged. Repeated failures require three 4625 events in a rolling ten-minute interval for the same account alias, source alias and logon type. Another finding appears when a 4624 success follows at least three matching failures still in that interval. A success resets that group. Missing grouping fields exclude a sign-in from correlation. A 4740 lockout gets Medium priority, repeated failures get Medium and 1102 log clearing gets High. Success after repeated failures also gets High. The highest finding determines priority. Empty samples or missing grouping data with no findings are Unrated. Low means no configured rule matched the sample.

Legitimate retries, service accounts, saved credentials and approved maintenance can explain findings. Check the original records and confirm activity through an independent trusted channel. Record IDs refer to the source log. Retain the original log separately under your own access controls.

## Optional Windows check

Check Windows asks for confirmation on each run. It invokes a fixed read-only PowerShell script to request up to the newest 200 matching local Security records from the last 24 hours. Frequent successful sign-ins may crowd out earlier activity. No continuous monitoring, remote access or system changes occur. The script uses target domain and user for grouping and the logged IP address or workstation name for source. It substitutes temporary aliases in memory. Missing or inconsistent fields can prevent matching. Aliases cannot reliably be compared across runs. Timestamps, record numbers and aliases may still be sensitive.

The collector runs with current permissions. Access denied, PowerShell policy or a timeout can make this unavailable. Use practice mode or prepared CSV instead. Keep NEXUS running as an ordinary user. No events can also mean auditing is unavailable. NEXUS logs the review mode, outcome and time. It does not automatically save event rows or call an AI provider. If you later choose to send ticket evidence to an external model, review and redact it first.

## Prepared CSV

Use the included SOC-practice.csv as a template. A generic Event Viewer export or EVTX file cannot be imported directly. Use UTF-8, at most 48,000 bytes and the following header in order.

    record,at,event,account,source,type
    101,2026-12-17T08:30:00+05:30,4625,U1,S1,3

Use unique numeric record IDs, ISO timestamps with timezone, and event numbers 4624, 4625, 4740 or 1102. Assign consistent U and S identifiers followed by one to six digits before importing. Use a dash for unknown account or source and leave the last field empty for unknown logon type. Do not include names, passwords or raw messages.
