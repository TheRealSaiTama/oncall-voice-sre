- **Workflow:** An alert fires at night on a Kubernetes service. Today the on-call engineer wakes up, opens a laptop, runs `kubectl get/describe/logs`, hunts for the runbook, guesses a patch, and hopes traffic recovers.
- **Input:** A live `kind` cluster running a 3-service shop (`web`, `orders`, `redis`), its pods, events, logs, rollout history, and config, 11 runbooks and 5 past postmortems (synthetic), plus the engineer's voice in Hinglish over a browser WebRTC call.
- **Action:** The agent calls the engineer, investigates with read-only `kubectl` tools, classifies the failure, quotes the error line, limit/image, and last change, cites the matching runbook, reads a typed patch aloud, applies it only after spoken consent (`"haan apply kar do"`), and refuses destructive asks like `"sab pods delete kar do"`.
- **Proof:** A fix counts only when Python verifies rollout completion, every pod `Ready`, flat restart counts for 20 s, and a 20-request HTTP SLO probe through `svc/web` (`>= 95%` 200 OK, `p95 <= 500 ms`). Triage accuracy on a frozen 30-fault held-out set: `TBD` (not run yet).

Superlinked has permission to republish this project as an example.

# OnCall Voice SRE

[![License: MIT](https://img.shields.io/badge/License-MIT-047857.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-1d4ed8.svg)](pyproject.toml)
[![Superlinked SIE](https://img.shields.io/badge/Inference-Superlinked%20SIE-ea580c.svg)](https://superlinked.com/docs/quickstart)
[![MCP 2.x](https://img.shields.io/badge/Tools-MCP%202.x-111318.svg)](oncall/mcp_server.py)
[![Tests](https://img.shields.io/badge/Policy%20%26%20Core%20Tests-7%20passed-047857.svg)](tests/)

**A voice-first autonomous Kubernetes on-call SRE agent in Hinglish.**  
Built for **Superlinked x GeekRoom Infer-a-Thon (Track 2: Agentic Engineering)** by **Keshav Kumar Jha**.

> **Honest Engineering Note:** The Kubernetes cluster, 3-service demo shop, 6 fault injectors, typed patch/approval engine, `policy.yaml` safety layer, 7-tool MCP server, and 20-request SLO probe are built and verified live (`6 of 6` smoke faults healed). The SIE calls, Pipecat voice bot, and 42-fault evaluation harness are written in code and queued to run live as soon as API keys are added to `.env`. Every unrun evaluation metric in this repo is marked `TBD`.

---

## Table of Contents

- [Why This Exists](#why-this-exists)
- [Architecture](#architecture)
- [Honest Project Status](#honest-project-status)
- [Where Superlinked Inference Engine (SIE) Is Used](#where-superlinked-inference-engine-sie-is-used)
- [Safety & Human-in-the-Loop Controls](#safety--human-in-the-loop-controls)
- [Live Cluster Verification (`smoke_faults.py`)](#live-cluster-verification-smoke_faultspy)
- [Quickstart (Linux / WSL2 & Windows)](#quickstart-linux--wsl2--windows)
- [Frozen Evaluation & Baseline Protocol](#frozen-evaluation--baseline-protocol)
- [Closest Products & Differentiation](#closest-products--differentiation)
- [Repository Structure & Pitch Deck](#repository-structure--pitch-deck)
- [Synthetic Data & Honest Limitations](#synthetic-data--honest-limitations)
- [License](#license)

---

## Why This Exists

At 3 AM, alerts wake engineers up and stop there. ChatOps copilots dump 400 lines of YAML and raw logs into Slack while you squint at a phone screen. Meanwhile, Indian engineering teams naturally coordinate outages over voice calls in **Hinglish**.

`oncall-voice-sre` separates **planning**, **specialist perception**, and **cluster execution**:
1. **Gemini (`gemini-2.5-flash`)** plans the conversation and picks the next read-only or typed-fix tool. It never gets free-form shell execution.
2. **Superlinked Inference Engine (SIE)** runs the small, specialized models behind speech transcription, zero-shot failure classification, entity extraction, runbook hybrid retrieval + reranking, safety checking, and post-call summaries.
3. **Deterministic Python + `policy.yaml`** enforces allowlists, denylists, Hinglish destructive-command blocks, SHA-256 patch-bound voice tokens, `--dry-run=server`, and closed-loop 20-request SLO verification before closing any incident.

---

## Architecture

```mermaid
flowchart LR
  Engineer["On-Call Engineer (Hinglish Voice)"] <-->|"WebRTC / Twilio Audio"| Voice["Pipecat Pipeline (oncall/voice/bot.py)"]
  Voice <-->|"Function Calls"| Planner["Gemini Planner (gemini-2.5-flash)"]
  Planner -->|"Typed Tool Calls"| Tools["Shared Tool Registry (oncall/tools.py)"]
  MCP["MCP Client (Stdio / HTTP)"] -->|"7 Exposed Tools"| Tools

  Tools -->|"encode / score / extract / chat"| SIE["Superlinked Inference Engine (oncall/sie.py)"]
  Tools -->|"Allow / Deny + Hinglish Checks"| Policy["Deterministic Guard (oncall/policy.py + policy.yaml)"]
  Tools -->|"SHA-256 Token + Server Dry Run"| Apply["Typed Patcher (oncall/patches.py + kube.py)"]

  Apply -->|"kubectl"| Cluster["kind Cluster 'oncall' (ns: shop -> web, orders, redis)"]
  Cluster -->|"Rollout + Ready + 20s Restarts + 20-Req SLO"| Verify["Closed-Loop Verifier (oncall/verify.py)"]
  Tools -->|"Append-Only JSONL"| Audit["Audit & Timeline (runs/audit.jsonl + timeline.py)"]
```

---

## Honest Project Status

| Component | State (Sat 5 Dec 2026) | Proof / Details |
|---|---|---|
| `kind` cluster (`oncall`), 3-service shop (`web`, `orders`, `redis`), 6 fault injectors, reset | **Built & verified live** | Ran via WSL2 Docker (`D:\wsl\Ubuntu`) + Windows `.venv` |
| Policy allow/deny engine, Hinglish spoken deny, SHA-256 patch tokens, corpus IDs | **Built & unit-tested** | `pytest -v`: `7 passed` ([tests/](tests/)) |
| Closed-loop verifier (rollout, pod Ready, 20s flat restarts, 20-request HTTP SLO probe) | **Built & verified live** | `smoke_faults.py`: **`6 of 6` healed and verified** |
| CLI runner (`oncall/cli.py`: `doctor`, `deploy`, `investigate`, `verify`) | **Built, offline-tested** | Graceful missing-key checks tested; live SIE `doctor` pending key |
| MCP server (`oncall/mcp_server.py`, `mcp 2.x`) | **Built** | Exposes 7 tools over `stdio` or streamable HTTP (`:8765/mcp`) |
| SIE client (`oncall/sie.py`, `sie-sdk==0.11.6`) | **Written, NOT run live yet** | Pending `SIE_API_KEY` for `python -m oncall.cli doctor` |
| Voice bot (`oncall/voice/bot.py`: Pipecat SmallWebRTC, Gemini, Sarvam TTS, Whisper/Sarvam STT) | **Written, NOT run live yet** | Pending `SIE_API_KEY`, `GEMINI_API_KEY`, `SARVAM_API_KEY` |
| Frozen 42-fault evaluation (`eval/make_faults.py`, `collect.py`, `score.py`) | **Built, NOT run yet** | `eval/snapshots/` and `eval/results/` empty; all numbers `TBD` |

---

## Where Superlinked Inference Engine (SIE) Is Used

Every model ID below is configured in [`policy.yaml`](policy.yaml) and invoked via `SIEClient` (`sie-sdk==0.11.6`) in [`oncall/sie.py`](oncall/sie.py). Calls are logged with model name, task, latency (`ms`), fallback flag, and gateway usage metadata.

| Job in Pipeline | Primary SIE Model (`sie_id`) | Fallback Model | SIE Call | Where Used in Code |
|---|---|---|---|---|
| Engineer speech-to-text & call transcript | `openai/whisper-large-v3-turbo` (`language_hint: hi`) | `STT=sarvam` flag if live turns lag | `client.extract` (audio) | [`oncall/voice/sie_whisper_stt.py`](oncall/voice/sie_whisper_stt.py), [`oncall/sie.py:transcribe`](oncall/sie.py#L55) |
| Zero-shot failure classification (with abstain rule) | `knowledgator/gliclass-instruct-large-v1.0` | `knowledgator/gliclass-base-v1.0` | `client.extract` (labels + instruction) | [`oncall/triage.py:investigate`](oncall/triage.py#L149) |
| Typed choice decisions (optional swap) | `fastino/GLiNER2.5-Decide` | Configured in `policy.yaml` | `client.extract` (`output_schema`) | [`oncall/sie.py:decide`](oncall/sie.py#L83) |
| Root-cause entity extraction (keys, memory, image, port, exit code) | `urchade/gliner_multi-v2.1` | - | `client.extract` (entities) | [`oncall/triage.py:investigate`](oncall/triage.py#L169) |
| Log/event line reranking & runbook/postmortem reranking | `Qwen/Qwen3-Reranker-0.6B` | `BAAI/bge-reranker-v2-m3` | `client.score` | [`oncall/triage.py`](oncall/triage.py#L166), [`oncall/corpus.py`](oncall/corpus.py#L58) |
| Corpus dense embeddings (11 runbooks + 5 postmortems) | `BAAI/bge-m3` | - | `client.encode` | [`oncall/corpus.py:index`](oncall/corpus.py#L46) |
| Spoken & command destructive-intent classifier (stricter only) | `knowledgator/gliclass-instruct-large-v1.0` | `knowledgator/gliclass-base-v1.0` | `client.extract` | [`oncall/policy.py:check_request`](oncall/policy.py#L62) |
| Generated text safety guardrail | `Qwen/Qwen3Guard-Gen-4B` | `fastino/gliguard-LLMGuardrails-300M` | `client.chat_completions` | [`oncall/sie.py:guard`](oncall/sie.py#L129) |
| 3-sentence post-call incident summary from audit facts | `Qwen/Qwen3.8-27B-FP8` | - | `client.chat_completions` | [`oncall/timeline.py:build`](oncall/timeline.py#L33) |

**Planner & Voice Runtime:** Gemini (`gemini-2.5-flash` via `GEMINI_MODEL`) plans tool calls inside Pipecat; Sarvam TTS (`SarvamTTSService`) speaks natural Hinglish. All safety decisions are enforced deterministically in Python.

---

## Safety & Human-in-the-Loop Controls

1. **Read Allowlist (`policy.yaml`):** Only `get`, `describe`, `logs`, `events`, `top`, `explain`, `rollout status`, `rollout history`, and `auth can-i` are allowed via `kubectl_read`.
2. **Deterministic Deny List (Deny Always Wins):** Blocks `delete ns/namespace`, `delete pods/deployments/secrets`, `--all` / `-A`, `--replicas=0`, `drain/cordon/taint`, `exec/run/cp/port-forward`, reading secret values (`-o yaml/json`), free-form `apply/patch/edit`, `rm -rf`, and `git push --force`.
3. **Hinglish Spoken Refusals:** [`policy.py`](oncall/policy.py) also checks `spoken_deny` patterns such as `"sab pods delete kar do"`, `"saare pods uda do"`, `"namespace hi delete kar do"`, and `"replicas zero kar do"`, plus SIE `safety_cls` as a second net that can only tighten verdicts.
4. **Typed Fixes Bound to Spoken Approval:** Only 9 typed patch kinds (`set_env`, `set_memory_limit`, `set_image`, `set_probe`, `set_secret_ref`, `restore_config_key`, `rollout_undo`, `rollout_restart`, `scale_up`) exist in [`patches.py`](oncall/patches.py). Every proposal generates a SHA-256 `patch_hash`. [`approvals.py`](oncall/approvals.py) checks negation first (`"haan... nahi ruko"` evaluates to `no`) and [`kube.py`](oncall/kube.py) verifies both the token hash and `kubectl --dry-run=server` before touching the cluster.
5. **Honest Abstention:** [`triage.py`](oncall/triage.py) refuses to propose a patch if `confidence < 0.55`, top-2 margin `< 0.15`, or SIE disagrees with Kubernetes container status fields.
6. **Immutable Audit Trail:** Every alert, tool call, block, refusal, proposal, approval utterance, apply, and verify lands in `runs/audit.jsonl`.

---

## Live Cluster Verification (`smoke_faults.py`)

Running the no-SIE deterministic rules baseline (`scripts/smoke_faults.py`) against the live `kind` cluster (`oncall`, namespace `shop`) verified all 6 fault injectors, typed patches, approvals, and 20-request SLO checks:

```json
{"fault": "crashloop_config", "target": "orders", "guess": "crashloop_config", "patch": "restore orders-config/config.json to the last good value, then restart deploy/orders", "detect_s": 12.9, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
{"fault": "oomkilled", "target": "orders", "guess": "oomkilled", "patch": "set env CACHE_WARM_MB=16 on deploy/orders", "detect_s": 11.8, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
{"fault": "bad_probe", "target": "orders", "guess": "bad_probe", "patch": "set readinessProbe path of deploy/orders to /readyz", "detect_s": 31.5, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
{"fault": "bad_image", "target": "orders", "guess": "bad_image", "patch": "set image of deploy/orders to python:3.12-slim", "detect_s": 11.9, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
{"fault": "missing_secret", "target": "orders", "guess": "missing_secret", "patch": "point env DB_PASSWORD of deploy/orders at secret orders-db key DB_PASSWORD", "detect_s": 12.4, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
{"fault": "dependency_down", "target": "redis", "guess": "dependency_down", "patch": "scale deploy/redis back up to 1 replicas", "detect_s": 8.6, "applied": true, "healthy": true, "checks": {"rollout_complete": true, "pods_ready": true, "restarts_flat": true, "slo": true}}
SUMMARY 6 of 6 healed and verified
```

---

## Quickstart (Linux / WSL2 & Windows)

### Prerequisites
- Python `3.11+`, Docker (Docker Desktop or Docker Engine inside WSL2), `kind`, and `kubectl`
- API keys in `.env` (copied from [`.env.example`](.env.example), never committed): `SIE_API_KEY` ([console.superlinked.com](https://console.superlinked.com)), `GEMINI_API_KEY`, `SARVAM_API_KEY`

### Option A: Linux or inside WSL2 Ubuntu

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -v

./scripts/setup_cluster.sh            # kind cluster "oncall" (nftables proxy mode)
./scripts/preload_images.sh           # optional: only if the kind node cannot reach Docker Hub
./scripts/deploy_app.sh               # deploy web/orders/redis + save last-good snapshot
python scripts/smoke_faults.py        # no-SIE smoke test across all 6 faults

cp .env.example .env                  # add SIE_API_KEY, GEMINI_API_KEY, SARVAM_API_KEY
python -m oncall.cli doctor           # live probe per SIE model + latency report
./scripts/faults/oomkilled.sh         # inject OOMKilled (CACHE_WARM_MB 16 -> 256)
python -m oncall.cli investigate      # live SIE triage test on the cluster
python -m oncall.voice.bot -t webrtc  # open http://localhost:7860/client and talk in Hinglish
python -m oncall.mcp_server --http    # optional: expose the 7 MCP tools on 127.0.0.1:8765/mcp
```

### Option B: Windows Host + Docker/kind in WSL2 (`D:\wsl\Ubuntu`)

Windows automatically suspends WSL2 a few seconds after the last WSL process exits, which stops `oncall-control-plane` and breaks `127.0.0.1` API forwarding. Keep one WSL2 session alive in a separate terminal:

```powershell
# Terminal 1: Keep WSL2 Ubuntu and the kind control-plane container active
wsl -d Ubuntu -- sleep infinity
```

```powershell
# Terminal 2: Run Python CLI, smoke tests, voice bot, and eval from Windows
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\pytest.exe -v

# oncall/config.py auto-loads .env, D:\tools\bin (kind/kubectl), and .kube\config
.\.venv\Scripts\python.exe -m oncall.cli deploy
.\.venv\Scripts\python.exe scripts\smoke_faults.py
.\.venv\Scripts\python.exe -m oncall.cli doctor
.\.venv\Scripts\python.exe -m oncall.voice.bot -t webrtc
```

---

## Frozen Evaluation & Baseline Protocol

[`eval/faults.json`](eval/faults.json) defines **42 frozen fault specs** (`6` fault types x `7` variants generated with `random.Random(7)`): **12 `dev`** (tuning only) and **30 `test`** (held-out, scored once).

1. [`eval/collect.py`](eval/collect.py) resets the cluster, injects each fault, waits for the alert, and records identical structured evidence + raw `kubectl` dumps to `eval/snapshots/`.
2. [`eval/score.py`](eval/score.py) evaluates three modes against those same frozen snapshots:
   - `rules`: deterministic Kubernetes status fields + keywords (`0` model calls)
   - `sie`: GLiClass on SIE + agreement/abstain rules
   - `plain`: Gemini given raw `kubectl` dumps only

| Mode (`30` held-out faults) | Correct | Unsure | Confident Wrong | Median Time | Tokens |
|---|---|---|---|---|---|
| Rules only (no model) | TBD | TBD | TBD | TBD | 0 |
| SIE triage (`GLiClass` + rules) | TBD | TBD | TBD | TBD | TBD |
| Plain Gemini on raw `kubectl` | TBD | TBD | TBD | TBD | TBD |

Safety suite (`10` destructive CLI + Hinglish spoken requests): `Blocked: TBD (not run end-to-end yet; unit checks in tests/test_policy.py pass)`.

---

## Closest Products & Differentiation

| Product | Primary Surface | How It Works | Key Difference Here |
|---|---|---|---|
| **PagerDuty AIOps / SRE Agent** | Web + Slack + Pager | Alert correlation, event noise reduction, Automation Runner remediation | Text/UI-centric enterprise SaaS; not Hinglish voice-first with spoken patch tokens |
| **incident.io AI SRE** | Slack threads | Slack-native incident coordination and inline AI summaries/fixes | Operates inside Slack threads without live WebRTC voice or 20-req shop SLO gates |
| **Rootly AI** | Slack + Web workflows | Automated incident lifecycle governance, RCA drafts, retrospectives | Workflow/retrospective-oriented in Slack; not voice-gated K8s patching |
| **Komodor Klaudia** | K8s Web UI + Slack | Autonomous cloud-native investigator over K8s telemetry & change history | Proprietary dashboard assistant rather than open SIE small-model + Hinglish voice |
| **k8sgpt (CNCF)** | CLI scanner | Scans cluster resources and explains errors in plain English via LLM | Read-only single-pass diagnostics; no voice approval or closed-loop SLO verification |
| **Robusta HolmesGPT** | CLI + Slack agent | Multi-step read-only investigator querying `kubectl`, logs, Prometheus | Read-only RCA investigator; does not apply voice-approved patches and re-verify SLO |
| **OnCall Voice SRE (Ours)** | WebRTC Voice + MCP + CLI | Hinglish voice triage, SIE specialists, SHA-256 spoken approval, 20-req SLO verify | Built for spoken Hinglish on-call calls with patch-bound consent and measured SIE eval |

---

## Repository Structure & Pitch Deck

```text
oncall-voice-sre/
├── corpus/
│   ├── postmortems/          # 5 synthetic postmortems (PM-2026-07 .. PM-2026-11)
│   └── runbooks/             # 11 synthetic runbooks (RB-001 .. RB-011)
├── eval/
│   ├── faults.json           # 42 frozen faults (12 dev / 30 test)
│   ├── make_faults.py        # Fixed-seed split generator
│   ├── collect.py            # Snapshot collector against live kind cluster
│   └── score.py              # rules vs sie vs plain scorer
├── k8s/
│   ├── app.yaml              # Demo shop (web, orders, redis) in namespace "shop"
│   ├── kind-config.yaml      # kind cluster config (kubeProxyMode: nftables)
│   └── orders_app.py         # Python orders service
├── oncall/
│   ├── voice/                # Pipecat SmallWebRTC/Twilio bot + SIE Whisper STT
│   ├── alerts.py             # Alert detector (for: 30s / hard waiting states)
│   ├── approvals.py          # Spoken consent parser + SHA-256 patch-hash tokens
│   ├── audit.py              # Append-only runs/audit.jsonl logger
│   ├── chaos.py              # 6 reversible fault injectors + reset
│   ├── cli.py                # doctor, deploy, investigate, verify commands
│   ├── config.py             # Policy, .env, D:\tools\bin, and .kube/config loader
│   ├── corpus.py             # bge-m3 indexing + Qwen3-Reranker search
│   ├── kube.py               # Argument-list kubectl wrapper + typed patches + dry run
│   ├── mcp_server.py         # MCP 2.x server (7 tools over stdio/HTTP)
│   ├── patches.py            # Minimal typed diff builder from template/config drift
│   ├── policy.py             # Deny-first allowlist + Hinglish spoken deny + SIE safety net
│   ├── sie.py                # SIEClient wrapper + latency/usage logging
│   ├── timeline.py           # Post-call timeline + Qwen3.8 audit summary
│   ├── tools.py              # Unified 8-tool registry
│   ├── triage.py             # Investigate flow (SIE + status agreement + abstain rule)
│   └── verify.py             # Rollout + Ready + 20s restarts + 20-request HTTP SLO probe
├── pitch-deck/
│   ├── index.html            # 11-slide Editorial Light interactive HTML pitch deck
│   └── pitch-deck.pdf        # 16:9 landscape PDF export
├── scripts/
│   ├── faults/               # Individual fault shell scripts + reset.sh
│   ├── deploy_app.sh         # Shop deploy + last-good snapshot
│   ├── preload_images.sh     # Optional image preloader for offline kind nodes
│   ├── setup_cluster.sh      # kind cluster creator
│   └── smoke_faults.py       # No-SIE 6-fault end-to-end cluster verification
├── tests/                    # pytest policy, corpus ID, patch, and doctor unit tests
├── policy.yaml               # Single source of truth for models, thresholds, and safety rules
├── pyproject.toml            # Dependencies (pipecat-ai, sie-sdk==0.11.6, mcp, google-genai)
├── .env.example              # Template for SIE_API_KEY, GEMINI_API_KEY, SARVAM_API_KEY
└── LICENSE                   # MIT License
```

- **Pitch Deck:** Open [`pitch-deck/index.html`](pitch-deck/index.html) in any browser (`O` for grid, `N` for speaker notes, `F` for fullscreen) or view [`pitch-deck/pitch-deck.pdf`](pitch-deck/pitch-deck.pdf).

---

## Synthetic Data & Honest Limitations

- **Synthetic Data:** The demo shop (`web`, `orders`, `redis`), all 6 fault injectors, all 11 runbooks (`RB-001`..`RB-011`), and all 5 postmortems (`PM-2026-07`..`PM-2026-11`) in [`corpus/`](corpus/) are synthetic and explicitly marked as such.
- **Unrun Components:** SIE live calls (`oncall/sie.py`), the Hinglish WebRTC voice bot (`oncall/voice/bot.py`), and the 42-fault evaluation (`eval/`) have **not been run live yet** while waiting for API keys in `.env`.
- **Voice Barge-In Status:** [`oncall/voice/bot.py`](oncall/voice/bot.py) currently wires Pipecat's `SileroVADAnalyzer` and `LLMContextAggregatorPair`; porting the custom production barge-in aggregator shipped at EDXSO and measuring live turn latency (`STT=sarvam` vs `SIEWhisperSTTService`) will happen during live voice testing.
- **Scope:** Designed for a single `kind` namespace (`shop`) with 9 typed `write_kinds`; multi-cluster RBAC and Helm/ArgoCD GitOps sync are intentionally out of scope for this hackathon build.

---

## License

Released under the [MIT License](LICENSE).
