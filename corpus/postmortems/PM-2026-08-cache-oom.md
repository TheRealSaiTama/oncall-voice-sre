---
title: Postmortem: orders OOMKilled after cache size bump
type: oomkilled
synthetic: true
---
# Postmortem: orders OOMKilled after cache size bump

> Synthetic document written for this demo. Not from a real company.
Date: 2026-08-02 (synthetic). Impact: intermittent 502s for 40 minutes.
What happened: CACHE_WARM_MB raised from 16 to 192 for a sale. Limit was 128Mi. Pods OOMKilled during warm up, exit 137.
Fix: reverted CACHE_WARM_MB to 16. Later raised limit to 256Mi in a planned change.
Lessons: revert the change first, tune limits later. Do not remove memory limits.
