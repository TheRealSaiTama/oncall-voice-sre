---
title: Postmortem: redis scaled to zero by a cleanup script
type: dependency_down
synthetic: true
---
# Postmortem: redis scaled to zero by a cleanup script

> Synthetic document written for this demo. Not from a real company.
Date: 2026-10-09 (synthetic). Impact: all orders failed 11 minutes.
What happened: a cost cleanup script scaled redis to 0 in prod. orders readiness failed with redis unreachable. An engineer first restarted orders, which did nothing.
Fix: scaled redis back to 1.
Lessons: block scale to zero in prod namespaces, look at dependencies before restarting the app.
