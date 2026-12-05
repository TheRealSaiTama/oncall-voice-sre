---
title: Postmortem: orders crashloop after payment_mode change
type: crashloop_config
synthetic: true
---
# Postmortem: orders crashloop after payment_mode change

> Synthetic document written for this demo. Not from a real company.
Date: 2026-07-14 (synthetic). Impact: checkout down 23 minutes.
What happened: a config rollout set payment_mode to "upi-v2" before the code supported it. orders exited with ConfigError on startup, CrashLoopBackOff on both replicas.
Detection: alert on orders availability. Time to diagnose: 14 minutes, most of it reading logs of the wrong pod.
Fix: restored payment_mode to "upi" and restarted orders.
Lessons: validate config keys in CI, keep the last good ConfigMap, read `logs --previous` first.
