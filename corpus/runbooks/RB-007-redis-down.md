---
title: Dependency down: redis unreachable
type: dependency_down
synthetic: true
---
# Dependency down: redis unreachable

> Synthetic document written for this demo. Not from a real company.
Symptoms: orders pods Running but not Ready, logs `readyz: redis redis:6379 unreachable`, web returns 502 for /api.
Check: is the redis deployment scaled down, crashing, or is the Service wrong? `kubectl get deploy redis`, `kubectl get endpoints redis`.
Fix: if redis was scaled to 0 by mistake, scale it back to its normal replica count. If redis is crashing, follow its own runbook. Do not restart orders, it is not the cause.
Verify: redis Ready, orders Ready, SLO probe passes.
