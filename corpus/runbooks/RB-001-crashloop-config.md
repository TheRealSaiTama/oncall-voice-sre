---
title: CrashLoopBackOff after a config change
type: crashloop_config
synthetic: true
---
# CrashLoopBackOff after a config change

> Synthetic document written for this demo. Not from a real company.
Symptoms: pods in CrashLoopBackOff, exit code 1, restarts climbing. Logs end with a line like `ConfigError: ...` or a JSON parse error.
Check:
1. `kubectl logs <pod> --previous --tail=40` and find the FATAL or ConfigError line.
2. Compare the ConfigMap with the last known good version (GitOps repo or snapshot).
3. Look at `kubectl rollout history` for a recent config rollout.
Fix: restore only the bad key to its last good value and restart the deployment. Do not edit unrelated keys.
Verify: pods Ready, restart count stable for 20s, SLO probe passes.
Do not: delete the pods by hand, they will crash again with the same config.
