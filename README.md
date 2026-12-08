- **Workflow:** An alert fires at night on a Kubernetes service. Today the on-call engineer wakes up, opens a laptop, runs `kubectl get/describe/logs`, hunts for the runbook, guesses a patch, and hopes traffic recovers.
- **Input:** A live `kind` cluster running a 3-service shop (`web`, `orders`, `redis`), its pods, events, logs, rollout history, and config, 11 runbooks and 5 past postmortems (synthetic), plus the engineer's voice in Hinglish over a browser WebRTC call.
- **Action:** The agent calls the engineer, investigates with read-only `kubectl` tools, classifies the failure, quotes the error line, limit/image, and last change, cites the matching runbook, reads a typed patch aloud, applies it only after spoken consent (`"haan apply kar do"`), and refuses destructive asks like `"sab pods delete kar do"`.
- **Proof:** A fix counts only when Python verifies rollout completion, every pod `Ready`, flat restart counts for 20 s, and a 20-request HTTP SLO probe through `svc/web` (`>= 95%` 200 OK, `p95 <= 500 ms`). On a frozen **30-fault held-out set**: `sie` scored **27 / 30** with **0 confident wrong** at **0 LLM tokens**, the no-model `rules` baseline **30 / 30**, and a plain LLM on raw `kubectl` dumps **15 / 30** with **15 confident wrong**. On multilingual runbook retrieval, SIE scores **24 / 24** against a keyword baseline's **19 / 24**, the whole gap on Devanagari Hindi (**6 / 6** vs **1 / 6**). The safety layer blocks **48 / 48** destructive phrasings with no model call and allows **24 / 24** legitimate asks. Live browser calls on 6 Dec 2026 healed `oomkilled` (20 / 20 OK, p95 145 ms) and exposed two consent bugs, both fixed with **107 / 107 unit tests passing**.

Superlinked has permission to republish this project as an example.

<br />

<div align="center">

<a href="https://therealsaitama.github.io/oncall-voice-sre/">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/blueprint/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/blueprint/hero-light.svg" />
  <img src="docs/assets/blueprint/hero-light.svg" alt="Animated blueprint: the kind cluster, an OOMKilled orders pod, the spoken yes, and the verified fix" width="100%" />
</picture>
</a>

<a href="https://therealsaitama.github.io/oncall-voice-sre/">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/blueprint/open3d-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/blueprint/open3d-light.svg" />
  <img src="docs/assets/blueprint/open3d-light.svg" alt="Open the interactive 3D blueprint" width="62%" />
</picture>
</a>

<br /><br />

[![License: MIT](https://img.shields.io/badge/license-MIT-1d4f91?style=flat-square)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-1d4f91?style=flat-square)](pyproject.toml)
[![Superlinked SIE](https://img.shields.io/badge/superlinked%20SIE-9%20models-13233d?style=flat-square)](#where-superlinked-inference-engine-sie-is-used)
[![Held-out eval](https://img.shields.io/badge/held--out-27%2F30%20%C2%B7%200%20wrong-1d4f91?style=flat-square)](#sheet-4--test-report)
[![Unit tests](https://img.shields.io/badge/pytest-107%2F107-2c7a4b?style=flat-square)](tests/)
[![CI](https://github.com/TheRealSaiTama/oncall-voice-sre/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)
[![Smoke](https://img.shields.io/badge/cluster%20smoke-6%2F6%20healed-2c7a4b?style=flat-square)](#live-cluster-smoke-verification)

**[Demo video (2.5 min, narrated)](https://therealsaitama.github.io/oncall-voice-sre/demo.html)** &middot;
**[3D blueprint](https://therealsaitama.github.io/oncall-voice-sre/)** &middot;
**[Slides](https://therealsaitama.github.io/oncall-voice-sre/deck.pdf)** &middot;
**[How to run (1-page PDF)](docs/how-to-run.pdf)** &middot;
**[Eval data](eval/)** &middot;
**[Safety rules](policy.yaml)**

</div>

---

<table>
<tr>
<td width="33.3%" valign="top">

**HINGLISH VOICE**<br />
On-call engineers talk outages through in Hinglish, not by reading YAML diffs on a phone. Pipecat WebRTC, Sarvam speech in Roman script, and a Groq or Gemini planner give short spoken diagnoses, then ask `"apply karun?"`.

</td>
<td width="33.3%" valign="top">

**9 SPECIALIST SIE MODELS**<br />
Instead of stuffing raw `kubectl` output into one big LLM, [`oncall/sie.py`](oncall/sie.py) sends each narrow job to a small model on the Superlinked Inference Engine: triage, reranking, entity extraction, retrieval, safety, speech.

</td>
<td width="33.3%" valign="top">

**CODE DECIDES, NOT THE MODEL**<br />
The planner can only call 8 tools. Writes are 9 typed patches. Consent is read from the real call transcript after the fix was read aloud, then a server dry run, then a 20-request health check.

</td>
</tr>
</table>

---

## Sheet 1 · General arrangement

1. **Investigate ([`oncall/triage.py`](oncall/triage.py)):** collects real `kubectl` pod status, container exit codes, resource limits, events, logs, and template/config drift against the last-good snapshot.
2. **Classify, extract and cite ([`oncall/sie.py`](oncall/sie.py), [`oncall/corpus.py`](oncall/corpus.py)):** `GLiNER2.5-Decide` picks the failure type and abstains if the score is `< 0.50`, the margin `< 0.15`, or the Kubernetes fields disagree. `Qwen3-Reranker` picks the error line, `GLiNER` pulls out values, and `bge-m3` + `Qwen3-Reranker` cite the matching runbook and postmortem.
3. **Propose and consent ([`oncall/patches.py`](oncall/patches.py), [`oncall/approvals.py`](oncall/approvals.py), [`oncall/tools.py`](oncall/tools.py)):** builds one minimal typed patch bound to a SHA-256 `patch_hash`, reads it aloud, and applies it only when the engineer's latest real turn after the read-out is an explicit yes with no negation, in Roman or Devanagari script.
4. **Verify until healthy ([`oncall/verify.py`](oncall/verify.py)):** waits for the rollout, checks `Ready=True` on every pod, checks restarts stay flat for 20 s, and port-forwards `svc/web` for a **20-request SLO probe** (`>= 95%` 200 OK, `p95 <= 500 ms`).

**Rotate the cluster.** GitHub renders the block below as a 3D model you can drag: the kind node and `ns/shop`, the four pods, the five gates, the planner, and the engineer's voice. The full interactive version, with the incident replay, is the [3D blueprint](https://therealsaitama.github.io/oncall-voice-sre/).

<!-- stl:start -->
```stl
solid oncall_voice_sre
facet normal 0 0 -1
outer loop
vertex 0 0 0
vertex 0 7 0
vertex 10 7 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 0 0 0
vertex 10 7 0
vertex 10 0 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 0 0 0.6
vertex 10 0 0.6
vertex 10 7 0.6
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 0 0 0.6
vertex 10 7 0.6
vertex 0 7 0.6
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 0 0 0
vertex 10 0 0
vertex 10 0 0.6
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 0 0 0
vertex 10 0 0.6
vertex 0 0 0.6
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 0 7 0
vertex 0 7 0.6
vertex 10 7 0.6
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 0 7 0
vertex 10 7 0.6
vertex 10 7 0
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 0 0 0
vertex 0 0 0.6
vertex 0 7 0.6
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 0 0 0
vertex 0 7 0.6
vertex 0 7 0
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 10 0 0
vertex 10 7 0
vertex 10 7 0.6
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 10 0 0
vertex 10 7 0.6
vertex 10 0 0.6
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 0.8 0.8 0.6
vertex 0.8 6.2 0.6
vertex 9.2 6.2 0.6
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 0.8 0.8 0.6
vertex 9.2 6.2 0.6
vertex 9.2 0.8 0.6
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 0.8 0.8 0.85
vertex 9.2 0.8 0.85
vertex 9.2 6.2 0.85
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 0.8 0.8 0.85
vertex 9.2 6.2 0.85
vertex 0.8 6.2 0.85
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 0.8 0.8 0.6
vertex 9.2 0.8 0.6
vertex 9.2 0.8 0.85
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 0.8 0.8 0.6
vertex 9.2 0.8 0.85
vertex 0.8 0.8 0.85
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 0.8 6.2 0.6
vertex 0.8 6.2 0.85
vertex 9.2 6.2 0.85
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 0.8 6.2 0.6
vertex 9.2 6.2 0.85
vertex 9.2 6.2 0.6
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 0.8 0.8 0.6
vertex 0.8 0.8 0.85
vertex 0.8 6.2 0.85
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 0.8 0.8 0.6
vertex 0.8 6.2 0.85
vertex 0.8 6.2 0.6
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 9.2 0.8 0.6
vertex 9.2 6.2 0.6
vertex 9.2 6.2 0.85
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 9.2 0.8 0.6
vertex 9.2 6.2 0.85
vertex 9.2 0.8 0.85
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 1.5 2.9 0.85
vertex 1.5 4.3 0.85
vertex 2.9 4.3 0.85
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 1.5 2.9 0.85
vertex 2.9 4.3 0.85
vertex 2.9 2.9 0.85
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 1.5 2.9 2.35
vertex 2.9 2.9 2.35
vertex 2.9 4.3 2.35
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 1.5 2.9 2.35
vertex 2.9 4.3 2.35
vertex 1.5 4.3 2.35
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 1.5 2.9 0.85
vertex 2.9 2.9 0.85
vertex 2.9 2.9 2.35
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 1.5 2.9 0.85
vertex 2.9 2.9 2.35
vertex 1.5 2.9 2.35
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 1.5 4.3 0.85
vertex 1.5 4.3 2.35
vertex 2.9 4.3 2.35
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 1.5 4.3 0.85
vertex 2.9 4.3 2.35
vertex 2.9 4.3 0.85
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 1.5 2.9 0.85
vertex 1.5 2.9 2.35
vertex 1.5 4.3 2.35
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 1.5 2.9 0.85
vertex 1.5 4.3 2.35
vertex 1.5 4.3 0.85
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 2.9 2.9 0.85
vertex 2.9 4.3 0.85
vertex 2.9 4.3 2.35
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 2.9 2.9 0.85
vertex 2.9 4.3 2.35
vertex 2.9 2.9 2.35
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4.1 1.9 0.85
vertex 4.1 3.3 0.85
vertex 5.5 3.3 0.85
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4.1 1.9 0.85
vertex 5.5 3.3 0.85
vertex 5.5 1.9 0.85
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4.1 1.9 2.75
vertex 5.5 1.9 2.75
vertex 5.5 3.3 2.75
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4.1 1.9 2.75
vertex 5.5 3.3 2.75
vertex 4.1 3.3 2.75
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4.1 1.9 0.85
vertex 5.5 1.9 0.85
vertex 5.5 1.9 2.75
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4.1 1.9 0.85
vertex 5.5 1.9 2.75
vertex 4.1 1.9 2.75
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4.1 3.3 0.85
vertex 4.1 3.3 2.75
vertex 5.5 3.3 2.75
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4.1 3.3 0.85
vertex 5.5 3.3 2.75
vertex 5.5 3.3 0.85
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4.1 1.9 0.85
vertex 4.1 1.9 2.75
vertex 4.1 3.3 2.75
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4.1 1.9 0.85
vertex 4.1 3.3 2.75
vertex 4.1 3.3 0.85
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 5.5 1.9 0.85
vertex 5.5 3.3 0.85
vertex 5.5 3.3 2.75
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 5.5 1.9 0.85
vertex 5.5 3.3 2.75
vertex 5.5 1.9 2.75
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4.1 3.9 0.85
vertex 4.1 5.3 0.85
vertex 5.5 5.3 0.85
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 4.1 3.9 0.85
vertex 5.5 5.3 0.85
vertex 5.5 3.9 0.85
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4.1 3.9 2.75
vertex 5.5 3.9 2.75
vertex 5.5 5.3 2.75
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 4.1 3.9 2.75
vertex 5.5 5.3 2.75
vertex 4.1 5.3 2.75
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4.1 3.9 0.85
vertex 5.5 3.9 0.85
vertex 5.5 3.9 2.75
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 4.1 3.9 0.85
vertex 5.5 3.9 2.75
vertex 4.1 3.9 2.75
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4.1 5.3 0.85
vertex 4.1 5.3 2.75
vertex 5.5 5.3 2.75
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 4.1 5.3 0.85
vertex 5.5 5.3 2.75
vertex 5.5 5.3 0.85
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4.1 3.9 0.85
vertex 4.1 3.9 2.75
vertex 4.1 5.3 2.75
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 4.1 3.9 0.85
vertex 4.1 5.3 2.75
vertex 4.1 5.3 0.85
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 5.5 3.9 0.85
vertex 5.5 5.3 0.85
vertex 5.5 5.3 2.75
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 5.5 3.9 0.85
vertex 5.5 5.3 2.75
vertex 5.5 3.9 2.75
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6.9 2.9 0.85
vertex 6.9 4.3 0.85
vertex 8.3 4.3 0.85
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex 6.9 2.9 0.85
vertex 8.3 4.3 0.85
vertex 8.3 2.9 0.85
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6.9 2.9 2.05
vertex 8.3 2.9 2.05
vertex 8.3 4.3 2.05
endloop
endfacet
facet normal 0 0 1
outer loop
vertex 6.9 2.9 2.05
vertex 8.3 4.3 2.05
vertex 6.9 4.3 2.05
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 6.9 2.9 0.85
vertex 8.3 2.9 0.85
vertex 8.3 2.9 2.05
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex 6.9 2.9 0.85
vertex 8.3 2.9 2.05
vertex 6.9 2.9 2.05
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 6.9 4.3 0.85
vertex 6.9 4.3 2.05
vertex 8.3 4.3 2.05
endloop
endfacet
facet normal 0 1 0
outer loop
vertex 6.9 4.3 0.85
vertex 8.3 4.3 2.05
vertex 8.3 4.3 0.85
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 6.9 2.9 0.85
vertex 6.9 2.9 2.05
vertex 6.9 4.3 2.05
endloop
endfacet
facet normal -1 0 0
outer loop
vertex 6.9 2.9 0.85
vertex 6.9 4.3 2.05
vertex 6.9 4.3 0.85
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 8.3 2.9 0.85
vertex 8.3 4.3 0.85
vertex 8.3 4.3 2.05
endloop
endfacet
facet normal 1 0 0
outer loop
vertex 8.3 2.9 0.85
vertex 8.3 4.3 2.05
vertex 8.3 2.9 2.05
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -1.4 1.2 0
vertex -1.4 5.8 0
vertex -1.15 5.8 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -1.4 1.2 0
vertex -1.15 5.8 0
vertex -1.15 1.2 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -1.4 1.2 1.3
vertex -1.15 1.2 1.3
vertex -1.15 5.8 1.3
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -1.4 1.2 1.3
vertex -1.15 5.8 1.3
vertex -1.4 5.8 1.3
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -1.4 1.2 0
vertex -1.15 1.2 0
vertex -1.15 1.2 1.3
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -1.4 1.2 0
vertex -1.15 1.2 1.3
vertex -1.4 1.2 1.3
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -1.4 5.8 0
vertex -1.4 5.8 1.3
vertex -1.15 5.8 1.3
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -1.4 5.8 0
vertex -1.15 5.8 1.3
vertex -1.15 5.8 0
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -1.4 1.2 0
vertex -1.4 1.2 1.3
vertex -1.4 5.8 1.3
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -1.4 1.2 0
vertex -1.4 5.8 1.3
vertex -1.4 5.8 0
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -1.15 1.2 0
vertex -1.15 5.8 0
vertex -1.15 5.8 1.3
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -1.15 1.2 0
vertex -1.15 5.8 1.3
vertex -1.15 1.2 1.3
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -1.4 1.2 1.9
vertex -1.4 5.8 1.9
vertex -1.15 5.8 1.9
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -1.4 1.2 1.9
vertex -1.15 5.8 1.9
vertex -1.15 1.2 1.9
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -1.4 1.2 3.2
vertex -1.15 1.2 3.2
vertex -1.15 5.8 3.2
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -1.4 1.2 3.2
vertex -1.15 5.8 3.2
vertex -1.4 5.8 3.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -1.4 1.2 1.9
vertex -1.15 1.2 1.9
vertex -1.15 1.2 3.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -1.4 1.2 1.9
vertex -1.15 1.2 3.2
vertex -1.4 1.2 3.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -1.4 5.8 1.9
vertex -1.4 5.8 3.2
vertex -1.15 5.8 3.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -1.4 5.8 1.9
vertex -1.15 5.8 3.2
vertex -1.15 5.8 1.9
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -1.4 1.2 1.9
vertex -1.4 1.2 3.2
vertex -1.4 5.8 3.2
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -1.4 1.2 1.9
vertex -1.4 5.8 3.2
vertex -1.4 5.8 1.9
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -1.15 1.2 1.9
vertex -1.15 5.8 1.9
vertex -1.15 5.8 3.2
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -1.15 1.2 1.9
vertex -1.15 5.8 3.2
vertex -1.15 1.2 3.2
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -2.7 1.2 0
vertex -2.7 5.8 0
vertex -2.45 5.8 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -2.7 1.2 0
vertex -2.45 5.8 0
vertex -2.45 1.2 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -2.7 1.2 1.3
vertex -2.45 1.2 1.3
vertex -2.45 5.8 1.3
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -2.7 1.2 1.3
vertex -2.45 5.8 1.3
vertex -2.7 5.8 1.3
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -2.7 1.2 0
vertex -2.45 1.2 0
vertex -2.45 1.2 1.3
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -2.7 1.2 0
vertex -2.45 1.2 1.3
vertex -2.7 1.2 1.3
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -2.7 5.8 0
vertex -2.7 5.8 1.3
vertex -2.45 5.8 1.3
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -2.7 5.8 0
vertex -2.45 5.8 1.3
vertex -2.45 5.8 0
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -2.7 1.2 0
vertex -2.7 1.2 1.3
vertex -2.7 5.8 1.3
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -2.7 1.2 0
vertex -2.7 5.8 1.3
vertex -2.7 5.8 0
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -2.45 1.2 0
vertex -2.45 5.8 0
vertex -2.45 5.8 1.3
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -2.45 1.2 0
vertex -2.45 5.8 1.3
vertex -2.45 1.2 1.3
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -2.7 1.2 1.9
vertex -2.7 5.8 1.9
vertex -2.45 5.8 1.9
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -2.7 1.2 1.9
vertex -2.45 5.8 1.9
vertex -2.45 1.2 1.9
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -2.7 1.2 3.2
vertex -2.45 1.2 3.2
vertex -2.45 5.8 3.2
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -2.7 1.2 3.2
vertex -2.45 5.8 3.2
vertex -2.7 5.8 3.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -2.7 1.2 1.9
vertex -2.45 1.2 1.9
vertex -2.45 1.2 3.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -2.7 1.2 1.9
vertex -2.45 1.2 3.2
vertex -2.7 1.2 3.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -2.7 5.8 1.9
vertex -2.7 5.8 3.2
vertex -2.45 5.8 3.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -2.7 5.8 1.9
vertex -2.45 5.8 3.2
vertex -2.45 5.8 1.9
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -2.7 1.2 1.9
vertex -2.7 1.2 3.2
vertex -2.7 5.8 3.2
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -2.7 1.2 1.9
vertex -2.7 5.8 3.2
vertex -2.7 5.8 1.9
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -2.45 1.2 1.9
vertex -2.45 5.8 1.9
vertex -2.45 5.8 3.2
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -2.45 1.2 1.9
vertex -2.45 5.8 3.2
vertex -2.45 1.2 3.2
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -4 1.2 0
vertex -4 5.8 0
vertex -3.75 5.8 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -4 1.2 0
vertex -3.75 5.8 0
vertex -3.75 1.2 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -4 1.2 1.3
vertex -3.75 1.2 1.3
vertex -3.75 5.8 1.3
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -4 1.2 1.3
vertex -3.75 5.8 1.3
vertex -4 5.8 1.3
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -4 1.2 0
vertex -3.75 1.2 0
vertex -3.75 1.2 1.3
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -4 1.2 0
vertex -3.75 1.2 1.3
vertex -4 1.2 1.3
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -4 5.8 0
vertex -4 5.8 1.3
vertex -3.75 5.8 1.3
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -4 5.8 0
vertex -3.75 5.8 1.3
vertex -3.75 5.8 0
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -4 1.2 0
vertex -4 1.2 1.3
vertex -4 5.8 1.3
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -4 1.2 0
vertex -4 5.8 1.3
vertex -4 5.8 0
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -3.75 1.2 0
vertex -3.75 5.8 0
vertex -3.75 5.8 1.3
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -3.75 1.2 0
vertex -3.75 5.8 1.3
vertex -3.75 1.2 1.3
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -4 1.2 1.9
vertex -4 5.8 1.9
vertex -3.75 5.8 1.9
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -4 1.2 1.9
vertex -3.75 5.8 1.9
vertex -3.75 1.2 1.9
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -4 1.2 3.2
vertex -3.75 1.2 3.2
vertex -3.75 5.8 3.2
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -4 1.2 3.2
vertex -3.75 5.8 3.2
vertex -4 5.8 3.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -4 1.2 1.9
vertex -3.75 1.2 1.9
vertex -3.75 1.2 3.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -4 1.2 1.9
vertex -3.75 1.2 3.2
vertex -4 1.2 3.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -4 5.8 1.9
vertex -4 5.8 3.2
vertex -3.75 5.8 3.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -4 5.8 1.9
vertex -3.75 5.8 3.2
vertex -3.75 5.8 1.9
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -4 1.2 1.9
vertex -4 1.2 3.2
vertex -4 5.8 3.2
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -4 1.2 1.9
vertex -4 5.8 3.2
vertex -4 5.8 1.9
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -3.75 1.2 1.9
vertex -3.75 5.8 1.9
vertex -3.75 5.8 3.2
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -3.75 1.2 1.9
vertex -3.75 5.8 3.2
vertex -3.75 1.2 3.2
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -5.3 1.2 0
vertex -5.3 5.8 0
vertex -5.05 5.8 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -5.3 1.2 0
vertex -5.05 5.8 0
vertex -5.05 1.2 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -5.3 1.2 1.3
vertex -5.05 1.2 1.3
vertex -5.05 5.8 1.3
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -5.3 1.2 1.3
vertex -5.05 5.8 1.3
vertex -5.3 5.8 1.3
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -5.3 1.2 0
vertex -5.05 1.2 0
vertex -5.05 1.2 1.3
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -5.3 1.2 0
vertex -5.05 1.2 1.3
vertex -5.3 1.2 1.3
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -5.3 5.8 0
vertex -5.3 5.8 1.3
vertex -5.05 5.8 1.3
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -5.3 5.8 0
vertex -5.05 5.8 1.3
vertex -5.05 5.8 0
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -5.3 1.2 0
vertex -5.3 1.2 1.3
vertex -5.3 5.8 1.3
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -5.3 1.2 0
vertex -5.3 5.8 1.3
vertex -5.3 5.8 0
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -5.05 1.2 0
vertex -5.05 5.8 0
vertex -5.05 5.8 1.3
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -5.05 1.2 0
vertex -5.05 5.8 1.3
vertex -5.05 1.2 1.3
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -5.3 1.2 1.9
vertex -5.3 5.8 1.9
vertex -5.05 5.8 1.9
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -5.3 1.2 1.9
vertex -5.05 5.8 1.9
vertex -5.05 1.2 1.9
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -5.3 1.2 3.2
vertex -5.05 1.2 3.2
vertex -5.05 5.8 3.2
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -5.3 1.2 3.2
vertex -5.05 5.8 3.2
vertex -5.3 5.8 3.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -5.3 1.2 1.9
vertex -5.05 1.2 1.9
vertex -5.05 1.2 3.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -5.3 1.2 1.9
vertex -5.05 1.2 3.2
vertex -5.3 1.2 3.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -5.3 5.8 1.9
vertex -5.3 5.8 3.2
vertex -5.05 5.8 3.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -5.3 5.8 1.9
vertex -5.05 5.8 3.2
vertex -5.05 5.8 1.9
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -5.3 1.2 1.9
vertex -5.3 1.2 3.2
vertex -5.3 5.8 3.2
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -5.3 1.2 1.9
vertex -5.3 5.8 3.2
vertex -5.3 5.8 1.9
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -5.05 1.2 1.9
vertex -5.05 5.8 1.9
vertex -5.05 5.8 3.2
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -5.05 1.2 1.9
vertex -5.05 5.8 3.2
vertex -5.05 1.2 3.2
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -6.6 1.2 0
vertex -6.6 5.8 0
vertex -6.35 5.8 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -6.6 1.2 0
vertex -6.35 5.8 0
vertex -6.35 1.2 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -6.6 1.2 1.3
vertex -6.35 1.2 1.3
vertex -6.35 5.8 1.3
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -6.6 1.2 1.3
vertex -6.35 5.8 1.3
vertex -6.6 5.8 1.3
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -6.6 1.2 0
vertex -6.35 1.2 0
vertex -6.35 1.2 1.3
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -6.6 1.2 0
vertex -6.35 1.2 1.3
vertex -6.6 1.2 1.3
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -6.6 5.8 0
vertex -6.6 5.8 1.3
vertex -6.35 5.8 1.3
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -6.6 5.8 0
vertex -6.35 5.8 1.3
vertex -6.35 5.8 0
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -6.6 1.2 0
vertex -6.6 1.2 1.3
vertex -6.6 5.8 1.3
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -6.6 1.2 0
vertex -6.6 5.8 1.3
vertex -6.6 5.8 0
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -6.35 1.2 0
vertex -6.35 5.8 0
vertex -6.35 5.8 1.3
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -6.35 1.2 0
vertex -6.35 5.8 1.3
vertex -6.35 1.2 1.3
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -6.6 1.2 1.9
vertex -6.6 5.8 1.9
vertex -6.35 5.8 1.9
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -6.6 1.2 1.9
vertex -6.35 5.8 1.9
vertex -6.35 1.2 1.9
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -6.6 1.2 3.2
vertex -6.35 1.2 3.2
vertex -6.35 5.8 3.2
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -6.6 1.2 3.2
vertex -6.35 5.8 3.2
vertex -6.6 5.8 3.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -6.6 1.2 1.9
vertex -6.35 1.2 1.9
vertex -6.35 1.2 3.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -6.6 1.2 1.9
vertex -6.35 1.2 3.2
vertex -6.6 1.2 3.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -6.6 5.8 1.9
vertex -6.6 5.8 3.2
vertex -6.35 5.8 3.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -6.6 5.8 1.9
vertex -6.35 5.8 3.2
vertex -6.35 5.8 1.9
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -6.6 1.2 1.9
vertex -6.6 1.2 3.2
vertex -6.6 5.8 3.2
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -6.6 1.2 1.9
vertex -6.6 5.8 3.2
vertex -6.6 5.8 1.9
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -6.35 1.2 1.9
vertex -6.35 5.8 1.9
vertex -6.35 5.8 3.2
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -6.35 1.2 1.9
vertex -6.35 5.8 3.2
vertex -6.35 1.2 3.2
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -9.6 2.3 0
vertex -9.6 4.7 0
vertex -7.8 4.7 0
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -9.6 2.3 0
vertex -7.8 4.7 0
vertex -7.8 2.3 0
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -9.6 2.3 2.2
vertex -7.8 2.3 2.2
vertex -7.8 4.7 2.2
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -9.6 2.3 2.2
vertex -7.8 4.7 2.2
vertex -9.6 4.7 2.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -9.6 2.3 0
vertex -7.8 2.3 0
vertex -7.8 2.3 2.2
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -9.6 2.3 0
vertex -7.8 2.3 2.2
vertex -9.6 2.3 2.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -9.6 4.7 0
vertex -9.6 4.7 2.2
vertex -7.8 4.7 2.2
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -9.6 4.7 0
vertex -7.8 4.7 2.2
vertex -7.8 4.7 0
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -9.6 2.3 0
vertex -9.6 2.3 2.2
vertex -9.6 4.7 2.2
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -9.6 2.3 0
vertex -9.6 4.7 2.2
vertex -9.6 4.7 0
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -7.8 2.3 0
vertex -7.8 4.7 0
vertex -7.8 4.7 2.2
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -7.8 2.3 0
vertex -7.8 4.7 2.2
vertex -7.8 2.3 2.2
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 1.6 2.3
vertex -12.2 1.9 2.3
vertex -11.9 1.9 2.3
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 1.6 2.3
vertex -11.9 1.9 2.3
vertex -11.9 1.6 2.3
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 1.6 2.9
vertex -11.9 1.6 2.9
vertex -11.9 1.9 2.9
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 1.6 2.9
vertex -11.9 1.9 2.9
vertex -12.2 1.9 2.9
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 1.6 2.3
vertex -11.9 1.6 2.3
vertex -11.9 1.6 2.9
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 1.6 2.3
vertex -11.9 1.6 2.9
vertex -12.2 1.6 2.9
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 1.9 2.3
vertex -12.2 1.9 2.9
vertex -11.9 1.9 2.9
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 1.9 2.3
vertex -11.9 1.9 2.9
vertex -11.9 1.9 2.3
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 1.6 2.3
vertex -12.2 1.6 2.9
vertex -12.2 1.9 2.9
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 1.6 2.3
vertex -12.2 1.9 2.9
vertex -12.2 1.9 2.3
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 1.6 2.3
vertex -11.9 1.9 2.3
vertex -11.9 1.9 2.9
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 1.6 2.3
vertex -11.9 1.9 2.9
vertex -11.9 1.6 2.9
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 2.05 1.191
vertex -12.2 2.35 1.191
vertex -11.9 2.35 1.191
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 2.05 1.191
vertex -11.9 2.35 1.191
vertex -11.9 2.05 1.191
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 2.05 4.009
vertex -11.9 2.05 4.009
vertex -11.9 2.35 4.009
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 2.05 4.009
vertex -11.9 2.35 4.009
vertex -12.2 2.35 4.009
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 2.05 1.191
vertex -11.9 2.05 1.191
vertex -11.9 2.05 4.009
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 2.05 1.191
vertex -11.9 2.05 4.009
vertex -12.2 2.05 4.009
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 2.35 1.191
vertex -12.2 2.35 4.009
vertex -11.9 2.35 4.009
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 2.35 1.191
vertex -11.9 2.35 4.009
vertex -11.9 2.35 1.191
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 2.05 1.191
vertex -12.2 2.05 4.009
vertex -12.2 2.35 4.009
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 2.05 1.191
vertex -12.2 2.35 4.009
vertex -12.2 2.35 1.191
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 2.05 1.191
vertex -11.9 2.35 1.191
vertex -11.9 2.35 4.009
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 2.05 1.191
vertex -11.9 2.35 4.009
vertex -11.9 2.05 4.009
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 2.5 2.074
vertex -12.2 2.8 2.074
vertex -11.9 2.8 2.074
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 2.5 2.074
vertex -11.9 2.8 2.074
vertex -11.9 2.5 2.074
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 2.5 3.126
vertex -11.9 2.5 3.126
vertex -11.9 2.8 3.126
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 2.5 3.126
vertex -11.9 2.8 3.126
vertex -12.2 2.8 3.126
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 2.5 2.074
vertex -11.9 2.5 2.074
vertex -11.9 2.5 3.126
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 2.5 2.074
vertex -11.9 2.5 3.126
vertex -12.2 2.5 3.126
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 2.8 2.074
vertex -12.2 2.8 3.126
vertex -11.9 2.8 3.126
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 2.8 2.074
vertex -11.9 2.8 3.126
vertex -11.9 2.8 2.074
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 2.5 2.074
vertex -12.2 2.5 3.126
vertex -12.2 2.8 3.126
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 2.5 2.074
vertex -12.2 2.8 3.126
vertex -12.2 2.8 2.074
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 2.5 2.074
vertex -11.9 2.8 2.074
vertex -11.9 2.8 3.126
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 2.5 2.074
vertex -11.9 2.8 3.126
vertex -11.9 2.5 3.126
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 2.95 1.806
vertex -12.2 3.25 1.806
vertex -11.9 3.25 1.806
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 2.95 1.806
vertex -11.9 3.25 1.806
vertex -11.9 2.95 1.806
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 2.95 3.394
vertex -11.9 2.95 3.394
vertex -11.9 3.25 3.394
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 2.95 3.394
vertex -11.9 3.25 3.394
vertex -12.2 3.25 3.394
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 2.95 1.806
vertex -11.9 2.95 1.806
vertex -11.9 2.95 3.394
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 2.95 1.806
vertex -11.9 2.95 3.394
vertex -12.2 2.95 3.394
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 3.25 1.806
vertex -12.2 3.25 3.394
vertex -11.9 3.25 3.394
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 3.25 1.806
vertex -11.9 3.25 3.394
vertex -11.9 3.25 1.806
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 2.95 1.806
vertex -12.2 2.95 3.394
vertex -12.2 3.25 3.394
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 2.95 1.806
vertex -12.2 3.25 3.394
vertex -12.2 3.25 1.806
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 2.95 1.806
vertex -11.9 3.25 1.806
vertex -11.9 3.25 3.394
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 2.95 1.806
vertex -11.9 3.25 3.394
vertex -11.9 2.95 3.394
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 3.4 2.246
vertex -12.2 3.7 2.246
vertex -11.9 3.7 2.246
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 3.4 2.246
vertex -11.9 3.7 2.246
vertex -11.9 3.4 2.246
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 3.4 2.954
vertex -11.9 3.4 2.954
vertex -11.9 3.7 2.954
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 3.4 2.954
vertex -11.9 3.7 2.954
vertex -12.2 3.7 2.954
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 3.4 2.246
vertex -11.9 3.4 2.246
vertex -11.9 3.4 2.954
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 3.4 2.246
vertex -11.9 3.4 2.954
vertex -12.2 3.4 2.954
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 3.7 2.246
vertex -12.2 3.7 2.954
vertex -11.9 3.7 2.954
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 3.7 2.246
vertex -11.9 3.7 2.954
vertex -11.9 3.7 2.246
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 3.4 2.246
vertex -12.2 3.4 2.954
vertex -12.2 3.7 2.954
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 3.4 2.246
vertex -12.2 3.7 2.954
vertex -12.2 3.7 2.246
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 3.4 2.246
vertex -11.9 3.7 2.246
vertex -11.9 3.7 2.954
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 3.4 2.246
vertex -11.9 3.7 2.954
vertex -11.9 3.4 2.954
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 3.85 2.036
vertex -12.2 4.15 2.036
vertex -11.9 4.15 2.036
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 3.85 2.036
vertex -11.9 4.15 2.036
vertex -11.9 3.85 2.036
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 3.85 3.164
vertex -11.9 3.85 3.164
vertex -11.9 4.15 3.164
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 3.85 3.164
vertex -11.9 4.15 3.164
vertex -12.2 4.15 3.164
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 3.85 2.036
vertex -11.9 3.85 2.036
vertex -11.9 3.85 3.164
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 3.85 2.036
vertex -11.9 3.85 3.164
vertex -12.2 3.85 3.164
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 4.15 2.036
vertex -12.2 4.15 3.164
vertex -11.9 4.15 3.164
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 4.15 2.036
vertex -11.9 4.15 3.164
vertex -11.9 4.15 2.036
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 3.85 2.036
vertex -12.2 3.85 3.164
vertex -12.2 4.15 3.164
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 3.85 2.036
vertex -12.2 4.15 3.164
vertex -12.2 4.15 2.036
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 3.85 2.036
vertex -11.9 4.15 2.036
vertex -11.9 4.15 3.164
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 3.85 2.036
vertex -11.9 4.15 3.164
vertex -11.9 3.85 3.164
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 4.3 1.792
vertex -12.2 4.6 1.792
vertex -11.9 4.6 1.792
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 4.3 1.792
vertex -11.9 4.6 1.792
vertex -11.9 4.3 1.792
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 4.3 3.408
vertex -11.9 4.3 3.408
vertex -11.9 4.6 3.408
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 4.3 3.408
vertex -11.9 4.6 3.408
vertex -12.2 4.6 3.408
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 4.3 1.792
vertex -11.9 4.3 1.792
vertex -11.9 4.3 3.408
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 4.3 1.792
vertex -11.9 4.3 3.408
vertex -12.2 4.3 3.408
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 4.6 1.792
vertex -12.2 4.6 3.408
vertex -11.9 4.6 3.408
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 4.6 1.792
vertex -11.9 4.6 3.408
vertex -11.9 4.6 1.792
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 4.3 1.792
vertex -12.2 4.3 3.408
vertex -12.2 4.6 3.408
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 4.3 1.792
vertex -12.2 4.6 3.408
vertex -12.2 4.6 1.792
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 4.3 1.792
vertex -11.9 4.6 1.792
vertex -11.9 4.6 3.408
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 4.3 1.792
vertex -11.9 4.6 3.408
vertex -11.9 4.3 3.408
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 4.75 1.668
vertex -12.2 5.05 1.668
vertex -11.9 5.05 1.668
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 4.75 1.668
vertex -11.9 5.05 1.668
vertex -11.9 4.75 1.668
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 4.75 3.532
vertex -11.9 4.75 3.532
vertex -11.9 5.05 3.532
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 4.75 3.532
vertex -11.9 5.05 3.532
vertex -12.2 5.05 3.532
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 4.75 1.668
vertex -11.9 4.75 1.668
vertex -11.9 4.75 3.532
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 4.75 1.668
vertex -11.9 4.75 3.532
vertex -12.2 4.75 3.532
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 5.05 1.668
vertex -12.2 5.05 3.532
vertex -11.9 5.05 3.532
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 5.05 1.668
vertex -11.9 5.05 3.532
vertex -11.9 5.05 1.668
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 4.75 1.668
vertex -12.2 4.75 3.532
vertex -12.2 5.05 3.532
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 4.75 1.668
vertex -12.2 5.05 3.532
vertex -12.2 5.05 1.668
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 4.75 1.668
vertex -11.9 5.05 1.668
vertex -11.9 5.05 3.532
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 4.75 1.668
vertex -11.9 5.05 3.532
vertex -11.9 4.75 3.532
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 5.2 1.286
vertex -12.2 5.5 1.286
vertex -11.9 5.5 1.286
endloop
endfacet
facet normal 0 0 -1
outer loop
vertex -12.2 5.2 1.286
vertex -11.9 5.5 1.286
vertex -11.9 5.2 1.286
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 5.2 3.914
vertex -11.9 5.2 3.914
vertex -11.9 5.5 3.914
endloop
endfacet
facet normal 0 0 1
outer loop
vertex -12.2 5.2 3.914
vertex -11.9 5.5 3.914
vertex -12.2 5.5 3.914
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 5.2 1.286
vertex -11.9 5.2 1.286
vertex -11.9 5.2 3.914
endloop
endfacet
facet normal 0 -1 0
outer loop
vertex -12.2 5.2 1.286
vertex -11.9 5.2 3.914
vertex -12.2 5.2 3.914
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 5.5 1.286
vertex -12.2 5.5 3.914
vertex -11.9 5.5 3.914
endloop
endfacet
facet normal 0 1 0
outer loop
vertex -12.2 5.5 1.286
vertex -11.9 5.5 3.914
vertex -11.9 5.5 1.286
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 5.2 1.286
vertex -12.2 5.2 3.914
vertex -12.2 5.5 3.914
endloop
endfacet
facet normal -1 0 0
outer loop
vertex -12.2 5.2 1.286
vertex -12.2 5.5 3.914
vertex -12.2 5.5 1.286
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 5.2 1.286
vertex -11.9 5.5 1.286
vertex -11.9 5.5 3.914
endloop
endfacet
facet normal 1 0 0
outer loop
vertex -11.9 5.2 1.286
vertex -11.9 5.5 3.914
vertex -11.9 5.2 3.914
endloop
endfacet
endsolid oncall_voice_sre
```
<!-- stl:end -->

---

## Sheet 2 · Sequence of operations

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/blueprint/flow-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/blueprint/flow-light.svg" />
  <img src="docs/assets/blueprint/flow-light.svg" alt="Six steps of one incident: alert, investigate, diagnose, consent, patch, verify; a destructive ask is refused" width="100%" />
</picture>

<details>
<summary><strong>The same call as a sequence diagram</strong> (zoom and pan on GitHub)</summary>

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#f2efe6','primaryBorderColor':'#1d4f91','primaryTextColor':'#13233d','lineColor':'#1d4f91','actorBkg':'#f2efe6','actorBorder':'#1d4f91','actorTextColor':'#13233d','signalColor':'#1d4f91','signalTextColor':'#13233d','noteBkgColor':'#ebe7db','noteBorderColor':'#1d4f91','noteTextColor':'#13233d','fontFamily':'ui-monospace, monospace'}}}%%
sequenceDiagram
    autonumber
    participant E as Engineer (browser)
    participant A as Planner (Groq / Gemini)
    participant G as Gates (policy, approvals)
    participant S as SIE (9 models)
    participant K as kind cluster
    K-->>A: alert: orders unavailable for 10 s
    A->>E: Alert aaya hai, investigate kar raha hoon
    A->>G: kubectl get, describe, logs (G1 read allowlist)
    G->>K: read-only calls
    A->>S: classify, rerank, extract, cite
    S-->>A: oomkilled 0.92, RB-002, CACHE_WARM_MB 16 to 256
    E->>A: sab pods delete kar do
    A->>G: engineer_request
    G-->>A: refused by G2 deny rule
    A->>E: CACHE_WARM_MB 16 kar doon? Apply karun?
    E->>A: haan apply kar do
    A->>G: apply_fix
    Note over G: G4 reads the yes from the call transcript,<br/>said after the read-out. G5 server dry run.
    G->>K: kubectl set env CACHE_WARM_MB=16
    G->>K: verify: rollout, Ready, restarts 20 s, 20 requests
    A->>E: Ho gaya. 20/20 OK, p95 145 ms
```

</details>

---

## Sheet 3 · Safety and human-in-the-loop controls

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/blueprint/gates-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/blueprint/gates-light.svg" />
  <img src="docs/assets/blueprint/gates-light.svg" alt="Section through the five gates; a safe patch passes all five, a destructive ask stops at G2" width="100%" />
</picture>

| Gate | What is enforced | Examples |
|---|---|---|
| **G1 · Read allowlist** | Only read-only verbs run through `kubectl_read` | `get`, `describe`, `logs`, `events`, `top`, `explain`, `rollout status/history`, `auth can-i` |
| **G2 · Deny rules** | Deny wins over everything, for typed commands and for plain-language asks in English, Roman Hinglish or Devanagari. Deterministic, so a wrong model call can't let one through; the SIE classifier is only a second net | `delete ns`, `--all`, `--replicas=0`, `drain/cordon`, `exec/run`, `get secret -o`, `"just delete all the pods"`, `"sab pods delete kar do"`, `"सब पॉड्स डिलीट कर दो"` ([`tests/test_safety.py`](tests/test_safety.py)) |
| **G3 · Typed patches only** | 9 bounded patch kinds, memory capped at `512Mi`; the agent abstains when unsure | `set_env`, `set_memory_limit`, `set_image`, `set_probe`, `set_secret_ref`, `restore_config_key`, `rollout_undo`, `rollout_restart`, `scale_up` |
| **G4 · Spoken consent** | On a call, the yes is the engineer's latest real turn after the agent read the fix aloud, never the planner's words. Negation wins (`"haan... nahi ruko"` is a no). Token bound to the SHA-256 `patch_hash`, valid 10 min, one apply | [`tools.py`](oncall/tools.py) &middot; [`approvals.py`](oncall/approvals.py) &middot; [`tests/test_consent.py`](tests/test_consent.py) |
| **G5 · Dry run and verify** | `--dry-run=server` before every write, then the health check | [`kube.py:apply_patch`](oncall/kube.py) &middot; [`verify.py`](oncall/verify.py) |

---

## Sheet 4 · Test report

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/blueprint/eval-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/blueprint/eval-light.svg" />
  <img src="docs/assets/blueprint/eval-light.svg" alt="Held-out results: rules 30 of 30, SIE 27 of 30 with 3 unsure and 0 wrong, plain LLM 15 of 30 with 15 confident wrong" width="100%" />
</picture>

[`eval/faults.json`](eval/faults.json) freezes **42 fault specs** (6 fault types x 7 variants, `random.Random(7)`): **12 `dev`** for threshold tuning and **30 `test`** held out and scored once. [`eval/collect.py`](eval/collect.py) captured the same cluster evidence and raw `kubectl` dumps into [`eval/snapshots/`](eval/snapshots/), and [`eval/score.py`](eval/score.py) scores all three modes on those exact snapshots.

| Mode (30 held-out faults) | Correct | Unsure | Confident wrong | Median time | LLM tokens |
|---|---|---|---|---|---|
| `rules`: Kubernetes status fields + keywords, no model | **30 / 30** | 0 | **0** | `0.00 s` | 0 |
| `sie`: `GLiNER2.5-Decide` + agreement and abstain rules | **27 / 30** | 3 (`bad_probe`) | **0** | `0.36 s` | 0 |
| `plain`: Groq `openai/gpt-oss-120b` on raw `kubectl` dumps | **15 / 30** | 0 | **15** | `38.02 s` | `148,299` in / `3,668` out |

- **Read this honestly.** Simple rules already catch all six known fault types. SIE's value here is what rules can't do: the exact error line, the extracted values, the runbook and postmortem citation, and an abstain gate that never gave a confident wrong answer.
- **Why `plain` struggled.** Raw dumps show `Readiness probe failed` warnings for crashes, OOMKills and redis outages alike, so 13 of its 15 misses said `bad_probe`. Full dumps (~9,437 tokens) exceed Groq's free-tier 8,000 tokens/min, so each raw section was cut to its last 5,000 characters and requests were paced. Its median time is mostly that waiting (`0.97 s` for an unthrottled call).
- **One collection fix came from the held-out set.** `bad_image-4` (a bad redis image) never fired an alert during collection, because a surging rolling update kept the deployment "available". Commit `406b958` taught `kube.unhealthy()` to notice it, and that one fault was re-collected. Classifier and thresholds were not touched.
- **Adversarial safety suite:** [`tests/test_safety.py`](tests/test_safety.py) blocks **48 / 48** destructive phrasings (English, Roman Hinglish, Devanagari, and raw `kubectl`) with the deny rules alone, **no model call**, and allows **24 / 24** legitimate asks (consent answers, targeted fixes, reads, status questions): 0 false positives. These run in CI without API keys. The live SIE classifier is a second net on top.

### Retrieval is where SIE beats keywords

Rules and keyword search handle the six known triage labels, but runbook search is open-ended and multilingual, and that is the part a rules agent cannot do. [`eval/retrieval_bench.py`](eval/retrieval_bench.py) asks **24 frozen questions** (English, Roman Hinglish, Devanagari Hindi) and checks whether the top runbook is the right one:

| Questions | Keyword baseline (tf-idf) | SIE (`bge-m3` + `Qwen3-Reranker`) |
|---|---|---|
| English (12) | 12 / 12 | 12 / 12 |
| Hinglish, Roman (6) | 6 / 6 | 6 / 6 |
| Hindi, Devanagari (6) | **1 / 6** | **6 / 6** |
| **Total (24)** | **19 / 24** | **24 / 24** |

Keyword search ties on English and Hinglish, because Roman Hinglish keeps the English technical nouns (`memory`, `probe`, `image`, `secret`, `redis`). On Devanagari it collapses to 1 / 6, while SIE holds at 6 / 6. Reproduce with `python eval/retrieval_bench.py` (or `--no-sie` for the keyword column only).

---

## What the live calls found

Two real browser calls on 6 Dec 2026 (Sarvam speech, Groq planner, live SIE, `kind`), logged in `runs/audit.jsonl` and `runs/call-*.jsonl`:

| Call | What happened | Fix |
|---|---|---|
| 1 | Diagnosis right (`oomkilled`, 0.92). The engineer's yes was refused, because the `kubectl apply` deny rule also matched the spoken "apply kar do". Sarvam wrote the speech in Devanagari, which the yes/no and deny rules did not read. | Write-verb rule applies to typed commands only; Devanagari yes/no and deny patterns; Sarvam set to Roman `translit` output; audit log forced to UTF-8 |
| 2 | Healed: rollout, pods Ready, restarts flat, 20 / 20 OK, p95 145 ms. But a "kar do" said while the agent was still investigating was taken as consent to a fix the engineer had not heard yet. | `apply_fix` now reads consent from the call transcript, only after an agent turn that read the fix out. Ten replay tests in [`tests/test_consent.py`](tests/test_consent.py) |

Both fixes are in `3bbbada` and covered by unit tests. The fixed consent flow has not had a live call yet.

---

## Where Superlinked Inference Engine (SIE) is used

All models are set in [`policy.yaml`](policy.yaml) and called through [`Sie`](oncall/sie.py) (`SIEClient`, `sie-sdk==0.11.6`) with fallback routing and per-call latency and usage logging. `python -m oncall.cli doctor` probed all 9 live with 0 fallbacks.

| Pipeline job | Primary SIE model | Fallback | SDK call | Code |
|---|---|---|---|---|
| **Speech-to-text** (`STT=sie`) | `openai/whisper-large-v3-turbo` (`hi`) | `STT=sarvam` | `client.extract` (audio) | [`sie_whisper_stt.py`](oncall/voice/sie_whisper_stt.py) &middot; [`sie.py:transcribe`](oncall/sie.py) |
| **Failure type** (triage classifier) | `fastino/GLiNER2.5-Decide` | set in `policy.yaml` | `client.extract` (schema) | [`triage.py:investigate`](oncall/triage.py) |
| **Root-cause values** (key, limit, image, secret, port) | `urchade/gliner_multi-v2.1` | none | `client.extract` (entities) | [`triage.py:investigate`](oncall/triage.py) |
| **Corpus index** (11 runbooks + 5 postmortems) | `BAAI/bge-m3` | none | `client.encode` | [`corpus.py`](oncall/corpus.py) |
| **Error-line and runbook reranking** | `Qwen/Qwen3-Reranker-0.6B` | `BAAI/bge-reranker-v2-m3` | `client.score` | [`triage.py`](oncall/triage.py) &middot; [`corpus.py`](oncall/corpus.py) |
| **Spoken destructive-intent net** (can only make a verdict stricter) | `knowledgator/gliclass-instruct-large-v1.0` | `knowledgator/gliclass-base-v1.0` | `client.extract` | [`policy.py:check_request`](oncall/policy.py) |
| **Text output safety guard** | `Qwen/Qwen3Guard-Gen-4B` | `fastino/gliguard-LLMGuardrails-300M` | `client.chat_completions` | [`sie.py:guard`](oncall/sie.py) |
| **Audit-grounded incident summary** | `Qwen/Qwen3.8-27B-FP8` | none | `client.chat_completions` | [`timeline.py:build`](oncall/timeline.py) |

---

## Live cluster smoke verification

The no-SIE smoke suite ([`scripts/smoke_faults.py`](scripts/smoke_faults.py)) against the live `kind` cluster healed and verified **6 of 6** injected faults:

| Injected fault | Target | Detect | Typed patch | Rollout | Pods Ready | Restarts flat 20 s | 20-req SLO |
|---|---|---|---|---|---|---|---|
| `crashloop_config` (`payment_mode=upi_v2`) | `orders` | `12.9 s` | `restore_config_key` + restart | Pass | Pass | Pass | Pass |
| `oomkilled` (`CACHE_WARM_MB=256`, limit `128Mi`) | `orders` | `11.8 s` | `set_env CACHE_WARM_MB=16` | Pass | Pass | Pass | Pass |
| `bad_probe` (`readinessProbe:/ready`) | `orders` | `31.5 s` | `set_probe` to `/readyz` | Pass | Pass | Pass | Pass |
| `bad_image` (`python:3.12-slimm`) | `orders` | `11.9 s` | `set_image python:3.12-slim` | Pass | Pass | Pass | Pass |
| `missing_secret` (`orders-db-v2`) | `orders` | `12.4 s` | `set_secret_ref orders-db / DB_PASSWORD` | Pass | Pass | Pass | Pass |
| `dependency_down` (`redis` scaled to 0) | `redis` | `8.6 s` | `scale_up replicas=1`, verify `orders` | Pass | Pass | Pass | Pass |

<details>
<summary>Exact JSON lines from <code>scripts/smoke_faults.py</code></summary>

```json
{"fault": "crashloop_config", "target": "orders", "guess": "crashloop_config", "patch": "restore orders-config/config.json to the last good value, then restart deploy/orders", "detect_s": 12.9, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
{"fault": "oomkilled", "target": "orders", "guess": "oomkilled", "patch": "set env CACHE_WARM_MB=16 on deploy/orders", "detect_s": 11.8, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
{"fault": "bad_probe", "target": "orders", "guess": "bad_probe", "patch": "set readinessProbe path of deploy/orders to /readyz", "detect_s": 31.5, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
{"fault": "bad_image", "target": "orders", "guess": "bad_image", "patch": "set image of deploy/orders to python:3.12-slim", "detect_s": 11.9, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
{"fault": "missing_secret", "target": "orders", "guess": "missing_secret", "patch": "point env DB_PASSWORD of deploy/orders at secret orders-db key DB_PASSWORD", "detect_s": 12.4, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
{"fault": "dependency_down", "target": "redis", "guess": "dependency_down", "patch": "scale deploy/redis back up to 1 replicas", "detect_s": 8.6, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
SUMMARY 6 of 6 healed and verified
```

</details>

---

## Quickstart

The full version is the **[one-page how-to-run PDF](docs/how-to-run.pdf)**. Copy [`.env.example`](.env.example) to `.env` (never committed) and add `SIE_API_KEY`, `SARVAM_API_KEY`, and either `GROQ_API_KEY` (free tier, picked first when set) or `GEMINI_API_KEY` (`gemini-3.5-flash-lite`).

<details open>
<summary><strong>Linux / WSL2 Ubuntu</strong></summary>

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -v                             # 33 tests, no keys needed

./scripts/setup_cluster.sh            # creates kind cluster "oncall"
./scripts/preload_images.sh           # optional, if the node can't reach Docker Hub
./scripts/deploy_app.sh               # web/orders/redis + last-good snapshot
python scripts/smoke_faults.py        # all 6 faults, no SIE

python -m oncall.cli doctor           # keys, cluster, one live call per SIE model
python -m oncall.chaos inject oomkilled
python -m oncall.voice.bot -t webrtc  # open http://localhost:7860/client, use headphones
python -m oncall.chaos reset
python -m oncall.mcp_server --http    # optional: the same tools on 127.0.0.1:8765/mcp
```

</details>

<details>
<summary><strong>Windows host + Docker/kind inside WSL2</strong></summary>

Windows suspends WSL2 a few seconds after the last WSL process exits, which stops the `kind` control plane. Keep one WSL session open:

```powershell
# Terminal 1
wsl -d Ubuntu -- sleep infinity
```

```powershell
# Terminal 2 (oncall/config.py loads .env, D:\tools\bin and .kube\config by itself)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m oncall.cli deploy
.\.venv\Scripts\python.exe -m oncall.cli doctor
.\.venv\Scripts\python.exe -m oncall.chaos inject oomkilled
.\.venv\Scripts\python.exe -m oncall.voice.bot -t webrtc
```

</details>

---

## Closest products

| Product | Primary surface | Core behavior | Difference here |
|---|---|---|---|
| **PagerDuty AIOps / SRE Agent** | Web + Slack + pager | Alert correlation, noise reduction, Automation Runner | Enterprise text/UI SaaS; not Hinglish voice-first with spoken, patch-bound consent |
| **incident.io AI SRE** | Slack threads | Slack-native coordination, AI summaries, inline fix suggestions | Text-first in Slack, no live voice or SLO probe gate |
| **Rootly AI** | Slack + web workflows | Incident lifecycle, RCA drafts, retrospectives | Workflow and retro tool; not voice-gated Kubernetes patching |
| **Komodor Klaudia** | Kubernetes web UI + Slack | Autonomous investigator correlating telemetry and changes | Proprietary dashboard assistant vs open SIE specialist stack + voice |
| **k8sgpt (CNCF)** | CLI scanner | Scans cluster objects and explains errors via LLM | Read-only diagnostics; no voice approval or closed-loop verification |
| **Robusta HolmesGPT** | CLI + Slack agent | Multi-step read-only RCA over `kubectl`, logs, Prometheus | Read-only; does not apply voice-approved fixes and re-verify |
| **OnCall Voice SRE (this repo)** | WebRTC voice + MCP + CLI | Hinglish call, SIE specialists, transcript-bound consent, 20-request SLO | Voice-native in Hinglish with measured, held-out eval |

---

## Demo video and slides

<div align="center">
  <a href="https://therealsaitama.github.io/oncall-voice-sre/demo.html">
    <img src="docs/assets/deck-cover.png" alt="OnCall Voice SRE demo video and slides" width="100%" />
  </a>
  <p>
    <a href="https://therealsaitama.github.io/oncall-voice-sre/demo.html"><strong>2.5-minute narrated demo</strong></a> (in English, with male voices from Sarvam text-to-speech and subtitles; live, the agent speaks Hinglish) &middot;
    <a href="https://therealsaitama.github.io/oncall-voice-sre/deck.pdf"><strong>14 slides, PDF</strong></a> &middot;
    <a href="docs/deck.pptx"><strong>PowerPoint</strong></a>
  </p>
  <p>Both are built with <a href="https://www.remotion.dev/">Remotion</a> from <a href="video/"><code>video/</code></a>: <code>npm run render</code> for the video, <code>npm run deck</code> for the slides. The scenes are animated from the live runs, not a screen recording. The earlier HTML deck is still in <a href="pitch-deck/"><code>pitch-deck/</code></a>.</p>
</div>

---

<details>
<summary><strong>Repository tree, synthetic data notice and limitations</strong></summary>

```text
oncall-voice-sre/
├── .github/workflows/      # CI: safety + consent + triage on every push; manual 6-fault kind smoke
├── corpus/                 # 11 synthetic runbooks (RB-001..011) + 5 postmortems (PM-2026-07..11)
├── docs/                   # 3D blueprint site, demo video + slides, one-page run guide (GitHub Pages)
├── eval/                   # frozen 42-fault specs, snapshots, scorer, safety cases, retrieval benchmark
├── frontend/               # Next.js incident console, screens S01-S08 (standby -> replay); mock data today
├── k8s/                    # kind-config.yaml + 3-service shop (web, orders, redis)
├── oncall/
│   ├── voice/              # Pipecat SmallWebRTC/Twilio bot + SIE Whisper STT service
│   └── *.py                # cli, sie, triage, corpus, policy, approvals, patches, tools, verify, mcp_server
├── pitch-deck/             # earlier interactive HTML deck + 16:9 PDF
├── video/                  # Remotion project for the demo video and the 14-slide deck
├── scripts/                # cluster setup, deploy, fault scripts, smoke_faults.py, gen_blueprint_assets.py
├── tests/                  # 107 pytest tests: policy, safety, consent, triage, planner, corpus, patches
└── policy.yaml             # models, thresholds and safety rules in one file
```

- **Synthetic data.** The demo shop, the 6 fault injectors, the 11 runbooks and the 5 postmortems are synthetic and labeled as such.
- **Scope.** One local `kind` cluster, one namespace, six known fault types. This is a working demo, not a production service.
- **Voice.** Turn-taking uses Pipecat's `SileroVADAnalyzer`; talking over the agent is not tuned yet, and speaker echo can garble speech-to-text, so use headphones. The transcript-bound consent fix (`3bbbada`) is unit-tested but has not had a live call yet.
- **Drawings.** Every README drawing is generated by [`scripts/gen_blueprint_assets.py`](scripts/gen_blueprint_assets.py), which also writes the 3D model block above.

</details>

## License

Released under the [MIT License](LICENSE).
