---
title: Postmortem: web rollout stuck on an image typo
type: bad_image
synthetic: true
---
# Postmortem: web rollout stuck on an image typo

> Synthetic document written for this demo. Not from a real company.
Date: 2026-09-21 (synthetic). Impact: none to users, deploy blocked 1 hour.
What happened: image tag typed as 1.27-alpinee. New pods ImagePullBackOff, old pods kept serving because maxUnavailable was 0.
Fix: set image back to nginx:1.27-alpine.
Lessons: pin images by digest in CI.
