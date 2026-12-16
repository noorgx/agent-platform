---
title: Incident process
groups: [engineering]
owner: Platform team
---
# Incident process

Severity:
- SEV1: customers cannot book or track shipments. Page on-call immediately, status page within 15 minutes.
- SEV2: a feature is degraded for many customers. Respond within 30 minutes.
- SEV3: minor bug with a workaround. Next working day.

The on-call engineer is incident commander until they hand over. Open a channel named inc-YYYYMMDD-short-name.

Every SEV1 and SEV2 gets a blameless postmortem within 5 working days, with action items in Jira.
