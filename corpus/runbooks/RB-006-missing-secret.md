---
title: CreateContainerConfigError: secret not found
type: missing_secret
synthetic: true
---
# CreateContainerConfigError: secret not found

> Synthetic document written for this demo. Not from a real company.
Symptoms: pods stuck in CreateContainerConfigError, events `Error: secret "x" not found` or `couldn't find key y in Secret`.
Check: which Secret and key the deployment references, and which Secrets exist (names and keys only, never print values).
Fix: point the reference back at the existing Secret and key from the previous revision. Creating a new Secret needs the service owner.
Verify: pods start and become Ready.
