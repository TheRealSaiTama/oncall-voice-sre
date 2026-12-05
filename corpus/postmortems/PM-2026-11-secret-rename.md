---
title: Postmortem: orders could not start after secret rename
type: missing_secret
synthetic: true
---
# Postmortem: orders could not start after secret rename

> Synthetic document written for this demo. Not from a real company.
Date: 2026-11-03 (synthetic). Impact: deploy blocked 30 minutes.
What happened: the deployment was changed to read orders-db-v2, which had not been created yet. CreateContainerConfigError.
Fix: pointed the reference back at orders-db.
Lessons: create secrets before the deploy that reads them.
