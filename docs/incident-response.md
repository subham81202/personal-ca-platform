# Incident Response & CERT-In 6-Hour Reporting Runbook

**Project:** AI-Powered Personal CA Platform (India-First)  
**Regulatory Baseline:** [CERT-In Cyber Security Directions (28 April 2022)](https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf) & [DPDP Rules, 2025](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2190014)

## 1. Severity Classification & SLA
- **SEV-1 (Critical):** Suspected cross-tenant data access, PAN/document exfiltration, compromised OIDC/KMS secret, or active malware execution. **CERT-In reporting SLA: within 6 hours of noticing.**
- **SEV-2 (High):** Incorrect tax calculation discovered in a released rule pack, sustained API outage, or failed backup integrity check.

## 2. Immediate Containment Playbook (0–60 Minutes)
1. **Isolate & Revoke:** Rotate affected OIDC/S3/KMS credentials in Secrets Manager; revoke active sessions; disable affected feature flags or put API gateway into maintenance mode.
2. **Preserve Evidence:** Snapshot PostgreSQL, object-storage access logs, and structured JSON application logs (all NTP-synchronized in UTC; retained ≥180 rolling days).
3. **Do Not Alter `audit_events`:** Export read-only copies for forensic review.

## 3. Statutory Notification (Within 6 Hours for Covered Incidents)
1. Compile incident summary (affected systems, UTC timeline, indicators of compromise, containment actions) without attaching raw customer tax documents unless formally ordered.
2. Submit report to CERT-In via designated reporting channel within 6 hours.
3. Follow Indian privacy counsel guidance for DPDP Data Protection Board and affected user notifications.

## 4. Recovery & Post-Incident Review
1. Restore from verified encrypted backup (`infrastructure/scripts/backup_and_restore_check.sh`) if database integrity is in doubt.
2. Publish a postmortem documenting root cause, preventive regression test added to CI, and rule-pack version bump if tax logic was affected.
