---
title: Deployment runbook
groups: [engineering]
owner: Platform team
---
# Deployment runbook

Deploys go through GitHub Actions. Merging to main deploys to staging automatically. Production deploys need a tagged release and one approval in the deploy workflow.

Deploy windows: Monday to Thursday, 09:00 to 16:00 CET. No production deploys on Fridays or before public holidays, except hotfixes.

Rollback: run the "rollback" workflow with the previous tag. It takes about 4 minutes. Database migrations must be backward compatible for one release so a rollback is always safe.

Feature flags live in the flags service; turn a flag off before rolling back if the flag caused the problem.
