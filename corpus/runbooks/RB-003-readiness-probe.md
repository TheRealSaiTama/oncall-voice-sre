---
title: Pods never become Ready (readiness probe)
type: bad_probe
synthetic: true
---
# Pods never become Ready (readiness probe)

> Synthetic document written for this demo. Not from a real company.
Symptoms: pods Running but 0/1 Ready, events `Readiness probe failed: HTTP probe failed with statuscode: 404`. A rollout stays stuck because maxUnavailable is 0, so old pods keep serving.
Check: probe path and port in the deployment vs the routes the app really serves (/healthz, /readyz).
Fix: set the probe path back to the path from the previous revision.
Verify: rollout completes, all replicas Ready.
