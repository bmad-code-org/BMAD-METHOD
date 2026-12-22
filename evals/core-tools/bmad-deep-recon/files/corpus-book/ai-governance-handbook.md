# Meridian AI Governance Handbook (2025 Edition with 2026 Amendments)

Document ID: MGH-2025-REV2
Effective Date: 2025-04-01 (Amended 2026-01-01; see Appendix B)

## Chapter 1: Scope and Risk Classification

### Section 1.1: Applicability

This handbook governs all automated decision systems operated by Meridian Financial Holdings and its regulated subsidiaries. Every production model or scoring pipeline must be classified into one of three risk tiers before deployment.

### Section 1.2: Risk Tiers

- **Tier-1 (High Risk):** Automated systems making or materially influencing credit underwriting, employment screening, insurance eligibility, or fraud account freezes.
- **Tier-2 (Moderate Risk):** Customer support routing, document classification, internal workflow prioritization, and marketing propensity scoring.
- **Tier-3 (Low Risk):** Developer productivity tooling, internal search ranking, and non-customer-facing summarization utilities.

## Chapter 2: Data Lineage and Model Registry

### Section 2.1: Training Dataset Manifests

Each Tier-1 and Tier-2 model release must register a SHA-256 dataset manifest in the central model registry prior to staging promotion. Manifests record source identifiers, collection date ranges, and known demographic coverage gaps.

### Section 2.2: Model Card Updates

Model cards must be refreshed upon any retraining cycle that alters feature weights by more than 5% or introduces a new input feature. Tier-3 systems are exempt from formal model card review.

## Chapter 3: Operational Logging and Audit Retention

### Section 3.1: Required Log Fields

Every inference call made by a Tier-1 or Tier-2 system must emit a structured audit record containing: request UUID, timestamp in UTC, model version identifier, hashed subject token, decision outcome, and top-three contributing feature codes. Raw personally identifiable information must not appear in inference logs.

### Section 3.2: Audit Log Retention Periods

Under the original 2025 baseline rule, all Tier-1 and Tier-2 inference audit logs shall be retained in immutable append-only storage for a minimum of **180 calendar days** from the date of the inference event. Tier-3 operational logs follow standard IT retention of 30 calendar days.

*Note: See Appendix B, Section B.1 for statutory retention amendments effective 2026-01-01.*

### Section 3.3: Incident Preservation Holds

Upon opening a regulatory inquiry or formal customer dispute, Legal Operations may place a preservation hold suspending automatic deletion for affected log partitions until written release by the General Counsel.

## Chapter 4: Human Oversight and Escalation

### Section 4.1: Mandatory Dual Human Sign-Off

Automated credit or employment denials cannot take final effect solely from model output when either of the following thresholds is met:

1. The individual credit exposure or annual compensation package exceeds **$50,000 USD**, OR
2. A single batch decision run adversely affects **more than 100 individuals** within a rolling 24-hour window.

When either threshold is triggered, **dual human sign-off** is mandatory: one domain underwriter (or HR compliance officer for employment) and one independent Risk Oversight reviewer must record written concurrence with timestamps prior to notification release.

### Section 4.2: Override Authority and Appeals

Single-reviewer human overrides are permitted for Tier-1 decisions below the Section 4.1 thresholds. Every override must capture a structured reason code and be sampled monthly by Internal Audit (minimum 10% random sample).

### Section 4.3: Training and Competency

Human reviewers authorized under Section 4.1 must complete annual bias-awareness and system-limitation certification administered by Model Risk Management.

## Chapter 5: External Standards and Third-Party Audits

### Section 5.1: Annual Independent Validation

Tier-1 systems undergo annual conceptual soundness and outcomes testing performed by an entity independent of the model development team.

### Section 5.2: Vendor Attestation

Third-party AI vendors providing embedded scoring APIs must furnish SOC 2 Type II reports and quarterly drift summaries.

### Section 5.3: Alignment with External Standards

Internal governance controls are mapped to external management system requirements, specifically **ISO/IEC 42001:2023 Clause 9.1** (monitoring, measurement, analysis, and evaluation) for continuous compliance verification. The full text of ISO/IEC 42001:2023 is maintained externally by ISO and is not reproduced in this handbook.

## Chapter 6: Internal Reporting Channels

### Section 6.1: Model Concern Escalation

Employees who observe anomalous model behavior, unlogged overrides, or policy deviations may report concerns to the Model Risk Hotline or Ethics Portal without retaliation.

### Section 6.2: Non-Retaliation Policy

Meridian strictly prohibits adverse employment action against any employee submitting a good-faith governance report. Substantiated reports are tracked to remediation by the Audit Committee.

## Appendix A: Glossary

- **Immutable storage:** Write-once, read-many (WORM) object storage with cryptographic tamper detection.
- **Rolling 24-hour window:** Continuous trailing 24-hour period measured to the minute from the timestamp of the current batch execution.

## Appendix B: 2026 Statutory Amendments

### Section B.1: Amendment to Section 3.2 (Audit Log Retention)

Effective **2026-01-01**, Section 3.2 is amended as follows to align with updated supervisory exam rules:

- **Tier-1 (High Risk) systems:** Minimum immutable audit log retention is increased from 180 calendar days to **365 calendar days** from the date of the inference event.
- **Tier-2 (Moderate Risk) systems:** Minimum immutable audit log retention remains **180 calendar days**.
- **Tier-3 (Low Risk) systems:** Unchanged at **30 calendar days**.

All Tier-1 storage lifecycle policies must be updated prior to the effective date. This amendment supersedes the 180-day Tier-1 figure in Section 3.2.
