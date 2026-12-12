# Harbor Health Scheduling: Modernization Brief

## Current state

Harbor Health runs clinic scheduling as one Java 8 monolith on WebLogic 12c, backed by Oracle 11g. Java 8 and Oracle 11g are both past vendor support, and the compliance team has flagged Oracle 11g for the next HIPAA audit in nine months. Four components are in scope:

- **patient-records**: patient demographics and insurance, about 2.1 million rows in Oracle 11g. Every other component reads it.
- **appointments**: booking and rescheduling for 40 clinics. Reads patient-records. About 18,000 bookings a day, and it is the revenue path: a booking outage stops clinic intake.
- **reminders**: SMS appointment reminders sent by an in-house cron job. Reads appointments.
- **fax-gateway**: sends referral faxes to outside specialists. Usage has fallen to about three faxes a month since the referral desk began moving to e-referral.

## Target state

The architecture spine (AD-3) puts every service on the shared Kubernetes platform with managed Postgres 16, and AD-7 standardizes outbound messages on the managed notification service.

## Decisions already made

- patient-records moves to managed Postgres 16 as-is (Replatform). The data migration means a rollback after cutover loses writes made since cutover. It runs in parallel with the old store first; the comparison matches records on patient MRN, never on timestamps, within a 15-minute window, and any unmatched record goes to the data-quality queue for manual reconciliation.
- appointments is rewritten as a service (Refactor) and ramps traffic 5%, then 25%, then 100%. Advance to the next step only after 24 hours with p95 latency under 300 ms and error rate under 0.5%. Roll back immediately if error rate exceeds 1% or p95 exceeds 800 ms for 10 minutes.
- reminders moves to the managed notification service (Replace) with a direct cutover.
- fax-gateway is retired (Retire). Turn it off only when it has sent zero faxes for 30 days, its referral log is exported to the records archive and verified, a 60-day rollback window has elapsed, and the referral desk is fully on e-referral.

## Cutover dependencies

appointments cannot cut over until patient-records has. reminders cannot cut over until appointments has. fax-gateway's retirement does not depend on the other three.
