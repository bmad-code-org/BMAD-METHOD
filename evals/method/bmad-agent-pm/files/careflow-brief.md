# CareFlow Initiative Brief (Raw Ops & Product Notes)

We're rolling out CareFlow across 14 outpatient clinics next quarter to stop losing patients in manual intake and lobby bottlenecks.

## What clinics actually need in Wave 1
- Patients should be able to complete registration, consent, and insurance card upload from their phone before arriving, OR check in on a lobby tablet when they walk in.
- Front-desk coordinators and nurses need a live waitroom board showing arrival status, priority triage flags, and real wait time updates.
- Automated SMS and email appointment reminders (48h and 2h before visit, one-tap confirm or reschedule) so fewer slots go unfilled.

## Outcomes & targets we are judged on
- **OKR-1 No-show rate:** Today baseline is 22% of scheduled visits. Leadership says we must hit at least 16% to consider Wave 1 passable, 12% is our target, and 8% would be world-class — measured weekly from EHR completed vs no-show visit ratio 14 days post-visit.
- **OKR-2 Median intake completion time:** Currently 6.5 min on clipboard. Passable floor 180 seconds, Good 90 seconds, Excellent 45 seconds — measured from check-in start event to ready-for-rooming timestamp.

## Hard rules we cannot violate
- Multi-tenant HIPAA isolation: Staff at Clinic A must NEVER read, search, or export patient records or intake payloads belonging to Clinic B.
- Zero PHI/PII in client analytics, crash reports, or application error logs.
- Every consent signature and check-in state transition writes an immutable audit event with actor ID and timestamp.

## Definitely NOT doing here
- Insurance eligibility clearinghouse adjudication, CPT coding, and patient copay/invoice billing remain in our existing billing vendor (out of scope).

## Still unsettled
- Open question: When a patient cancels under 2 hours, should automatic waitlist backfill prioritize earliest check-in, clinical urgency score, or longest-waiting request?
