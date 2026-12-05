---
title: OOMKilled pods
type: oomkilled
synthetic: true
---
# OOMKilled pods

> Synthetic document written for this demo. Not from a real company.
Symptoms: last state `OOMKilled`, exit code 137, restarts. `kubectl describe pod` shows Limits memory.
Check:
1. What changed? A new env like a bigger cache size, a new version, more traffic.
2. Current memory limit vs what the process asks for at startup.
Fix, in order of preference:
a) If a recent change raised memory use (cache size, batch size), revert that change.
b) Otherwise raise the memory limit one step (for example 128Mi to 256Mi). Never above 512Mi without the service owner.
Verify: no new OOMKilled for 2 minutes, pods Ready, SLO probe passes.
Do not: remove the limit entirely.
