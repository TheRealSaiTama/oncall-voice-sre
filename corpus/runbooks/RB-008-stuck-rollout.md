---
title: Rollout stuck: ProgressDeadlineExceeded
type: bad_image
synthetic: true
---
# Rollout stuck: ProgressDeadlineExceeded

> Synthetic document written for this demo. Not from a real company.
Symptoms: `kubectl rollout status` times out, condition ProgressDeadlineExceeded. Causes: image pull errors, failing readiness probe, missing secret, crash on start.
Check the newest ReplicaSet's pods and events first, then the template diff vs the previous revision.
Fix: revert only the field that changed in the newest revision. Rolling back to the previous revision is acceptable if the diff is large.
Verify: rollout completes.
