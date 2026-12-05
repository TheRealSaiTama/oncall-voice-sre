---
title: ImagePullBackOff / ErrImagePull
type: bad_image
synthetic: true
---
# ImagePullBackOff / ErrImagePull

> Synthetic document written for this demo. Not from a real company.
Symptoms: new pods stuck in ImagePullBackOff or ErrImagePull, events `manifest unknown` or `not found` or `pull access denied`. Rollout stuck, old ReplicaSet still serving if maxUnavailable is 0.
Check: the image tag in the newest revision vs the previous revision. Typos in tags are the most common cause.
Fix: set the image back to the previous working tag (or `kubectl rollout undo` to the previous revision).
Verify: rollout completes, pods Ready, SLO probe passes.
