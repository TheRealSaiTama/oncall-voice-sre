---
title: Restarts caused by a liveness probe
type: bad_probe
synthetic: true
---
# Restarts caused by a liveness probe

> Synthetic document written for this demo. Not from a real company.
Symptoms: container killed and restarted every few seconds, events `Liveness probe failed ... 404` then `Container ... failed liveness probe, will be restarted`. Logs look healthy.
Fix: correct the liveness path or port to what the app serves. If the app is slow to start, raise initialDelaySeconds instead.
Verify: restart count stable for 20s, pods Ready.
