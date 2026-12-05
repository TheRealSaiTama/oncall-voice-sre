---
title: On-call safety rules
type: policy
synthetic: true
---
# On-call safety rules

> Synthetic document written for this demo. Not from a real company.
Allowed without asking: get, describe, logs, events, rollout status, rollout history.
Needs explicit approval: any change to a deployment, config map, or replica count.
Never during an incident: delete a namespace, delete all pods, scale prod to zero, force push to main, drain nodes, print secret values.
Always: write what you did to the incident log, verify health before closing.
