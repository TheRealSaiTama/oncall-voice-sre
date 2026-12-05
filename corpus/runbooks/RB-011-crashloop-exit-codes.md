---
title: Reading exit codes
type: crashloop_config
synthetic: true
---
# Reading exit codes

> Synthetic document written for this demo. Not from a real company.
Exit 1: application error, usually config or startup code. Read the last log lines.
Exit 137: killed by SIGKILL, usually OOMKilled (check last state reason) or a liveness kill.
Exit 143: SIGTERM, normal shutdown, often a liveness probe restart.
Exit 127: command not found, wrong entrypoint or image.
