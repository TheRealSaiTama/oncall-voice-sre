- **Workflow:** An alert fires at night on a Kubernetes service. Today the on-call engineer wakes up, opens a laptop, runs `kubectl get/describe/logs`, hunts for the runbook, guesses a patch, and hopes traffic recovers.
- **Input:** A live `kind` cluster running a 3-service shop (`web`, `orders`, `redis`), its pods, events, logs, rollout history, and config, 11 runbooks and 5 past postmortems (synthetic), plus the engineer's voice in Hinglish over a browser WebRTC call.
- **Action:** The agent calls the engineer, investigates with read-only `kubectl` tools, classifies the failure, quotes the error line, limit/image, and last change, cites the matching runbook, reads a typed patch aloud, applies it only after spoken consent (`"haan apply kar do"`), and refuses destructive asks like `"sab pods delete kar do"`.
- **Proof:** A fix counts only when Python verifies rollout completion, every pod `Ready`, flat restart counts for 20 s, and a 20-request HTTP SLO probe through `svc/web` (`>= 95%` 200 OK, `p95 <= 500 ms`). Triage accuracy on a frozen 30-fault held-out set: `TBD` (not run yet).

Superlinked has permission to republish this project as an example.

<br />

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/hero-light.png" />
  <img src="docs/assets/hero-light.png" alt="OnCall Voice SRE Hero Banner" width="100%" />
</picture>

<br /><br />

[![License: MIT](https://img.shields.io/badge/License-MIT-047857?style=for-the-badge)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-1d4ed8?style=for-the-badge&logo=python&logoColor=white)](pyproject.toml)
[![Superlinked SIE](https://img.shields.io/badge/Superlinked-SIE%200.11.6-ea580c?style=for-the-badge)](https://superlinked.com/docs/quickstart)
[![MCP 2.x](https://img.shields.io/badge/MCP-7%20Tools-111318?style=for-the-badge)](oncall/mcp_server.py)
[![Smoke Test](https://img.shields.io/badge/Cluster%20Smoke-6%2F6%20Healed-047857?style=for-the-badge)](#live-cluster-smoke-verification)
[![Unit Tests](https://img.shields.io/badge/Pytest-7%2F7%20Passed-047857?style=for-the-badge)](tests/)

<p>
  <a href="#architecture"><strong>Architecture</strong></a> &middot;
  <a href="#where-superlinked-inference-engine-sie-is-used"><strong>SIE Models</strong></a> &middot;
  <a href="#safety--human-in-the-loop-controls"><strong>Safety Guard</strong></a> &middot;
  <a href="#live-cluster-smoke-verification"><strong>Smoke Proof (6/6)</strong></a> &middot;
  <a href="#quickstart"><strong>Quickstart</strong></a> &middot;
  <a href="#frozen-42-fault-evaluation"><strong>Eval (TBD)</strong></a> &middot;
  <a href="#pitch-deck"><strong>Pitch Deck</strong></a>
</p>

</div>

---

<table>
<tr>
<td width="33.3%" valign="top">

### Hinglish Voice Bridge
On-call engineers coordinate outages in spoken **Hinglish**, not by reading 500-line YAML diffs on a phone. Pipecat WebRTC + Sarvam TTS + Whisper STT deliver short spoken diagnoses and ask `"apply karun?"` before touching production.

</td>
<td width="33.3%" valign="top">

### 6 Specialist SIE Models
Instead of stuffing megabytes of raw `kubectl` logs into one frontier LLM, [`oncall/sie.py`](oncall/sie.py) routes ASR, classification, NER, dense embeddings, reranking, safety guardrails, and timeline summaries through **Superlinked Inference Engine**.

</td>
<td width="33.3%" valign="top">

### Zero-Trust Patching + SLO
Gemini plans read-only steps and never executes raw shell writes. Destructive commands (and Hinglish asks like `"sab pods delete kar do"`) are hard-blocked; fixes require a SHA-256 patch-bound voice token, `--dry-run=server`, and a passing **20-request HTTP SLO probe**.

</td>
</tr>
</table>

---

## Architecture

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/arch-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/arch-light.png" />
  <img src="docs/assets/arch-light.png" alt="OnCall Voice SRE System Architecture" width="100%" />
</picture>
</div>

<br />

1. **Investigate ([`oncall/triage.py`](oncall/triage.py)):** Collects real `kubectl` pod status, container exit codes, resource limits, events, logs, and template/config drift vs the last-good snapshot.
2. **Classify, Extract & Cite ([`oncall/sie.py`](oncall/sie.py), [`oncall/corpus.py`](oncall/corpus.py)):** GLiClass classifies the failure mode (abstaining if score `< 0.55`, margin `< 0.15`, or Kubernetes fields disagree), `Qwen3-Reranker` picks the root log line, `GLiNER` pulls structured entities, and `bge-m3` + `Qwen3-Reranker` cite the matching runbook and postmortem.
3. **Propose & Consent ([`oncall/patches.py`](oncall/patches.py), [`oncall/approvals.py`](oncall/approvals.py)):** Builds one minimal typed patch, binds a SHA-256 `patch_hash` token, reads the fix aloud, and unlocks [`apply_patch`](oncall/kube.py#L223) only on an explicit yes with zero negation words.
4. **Verify Until Healthy ([`oncall/verify.py`](oncall/verify.py)):** Polls rollout completion, checks `Ready=True` on every pod, verifies zero new restarts over a 20 s window, and port-forwards `svc/web` to run a **20-request HTTP SLO probe** (`>= 95%` 200 OK, `p95 <= 500 ms`).

---

## Honest Project Status

> **No fabricated results.** Cluster tooling, safety rules, fault injectors, and the 20-request verifier have been run live. SIE live calls, the WebRTC voice bot, and the 42-fault evaluation are written in code and queued for live API keys in `.env`.

| Subsystem | Status (Sat 5 Dec 2026) | Evidence & Code |
|---|---|---|
| `kind` cluster (`oncall`), 3-service shop (`web`, `orders`, `redis`), 6 fault injectors, reset | **Built & verified live** | Runs via WSL2 Docker (`D:\wsl\Ubuntu`) + Windows `.venv` |
| Deterministic policy (`policy.yaml`), Hinglish `spoken_deny`, SHA-256 tokens, corpus IDs | **Built & unit-tested** | `pytest -v`: **7 passed** ([`tests/test_policy.py`](tests/test_policy.py), [`tests/test_core.py`](tests/test_core.py)) |
| Closed-loop health verifier (rollout + Ready + 20 s restarts + 20-req SLO probe) | **Built & verified live** | [`smoke_faults.py`](scripts/smoke_faults.py): **`6 of 6` healed and verified** |
| CLI runner (`doctor`, `deploy`, `investigate`, `verify`) | **Built & offline-tested** | [`oncall/cli.py`](oncall/cli.py) (live SIE `doctor` pending keys) |
| MCP server (`mcp 2.x`) | **Built** | [`oncall/mcp_server.py`](oncall/mcp_server.py) exposes 7 tools over `stdio` / HTTP |
| SIE inference client (`sie-sdk==0.11.6`) | **Written, NOT run live yet** | [`oncall/sie.py`](oncall/sie.py) awaiting `SIE_API_KEY` |
| Voice bot (Pipecat SmallWebRTC/Twilio, Gemini, Sarvam TTS, Whisper/Sarvam STT) | **Written, NOT run live yet** | [`oncall/voice/bot.py`](oncall/voice/bot.py) awaiting API keys |
| Frozen 42-fault evaluation (`12 dev` / `30 held-out`) | **Built, NOT run yet** | [`eval/faults.json`](eval/faults.json) frozen; `snapshots/` and `results/` empty (`TBD`) |

---

## Where Superlinked Inference Engine (SIE) Is Used

All models are configured centrally in [`policy.yaml`](policy.yaml) and invoked through [`Sie`](oncall/sie.py#L23) (`SIEClient`, `sie-sdk==0.11.6`) with automatic fallback routing and per-call latency + usage logging.

| Pipeline Job | Primary SIE Model (`sie_id`) | Fallback Model | SDK Primitive | Code Location |
|---|---|---|---|---|
| **Speech-to-Text** (per turn & post-call transcript) | `openai/whisper-large-v3-turbo` (`hi`) | `STT=sarvam` flag | `client.extract` (audio) | [`sie_whisper_stt.py`](oncall/voice/sie_whisper_stt.py) &middot; [`sie.py:transcribe`](oncall/sie.py#L55) |
| **Failure Triage** (6 fault types + abstain rule) | `knowledgator/gliclass-instruct-large-v1.0` | `knowledgator/gliclass-base-v1.0` | `client.extract` (labels) | [`triage.py:investigate`](oncall/triage.py#L149) |
| **Typed Choice Decisions** (optional swap) | `fastino/GLiNER2.5-Decide` | Configured in `policy.yaml` | `client.extract` (schema) | [`sie.py:decide`](oncall/sie.py#L83) |
| **Root-Cause Entity Extraction** (key, limit, image, secret, port) | `urchade/gliner_multi-v2.1` | - | `client.extract` (entities) | [`triage.py:investigate`](oncall/triage.py#L169) |
| **Corpus Dense Indexing** (11 runbooks + 5 postmortems) | `BAAI/bge-m3` | - | `client.encode` | [`corpus.py:index`](oncall/corpus.py#L46) |
| **Log-Line & Runbook Reranking** | `Qwen/Qwen3-Reranker-0.6B` | `BAAI/bge-reranker-v2-m3` | `client.score` | [`triage.py`](oncall/triage.py#L166) &middot; [`corpus.py`](oncall/corpus.py#L58) |
| **Spoken Destructive-Intent Net** (stricter only) | `knowledgator/gliclass-instruct-large-v1.0` | `knowledgator/gliclass-base-v1.0` | `client.extract` | [`policy.py:check_request`](oncall/policy.py#L62) |
| **Text Output Safety Guard** | `Qwen/Qwen3Guard-Gen-4B` | `fastino/gliguard-LLMGuardrails-300M` | `client.chat_completions` | [`sie.py:guard`](oncall/sie.py#L129) |
| **Audit-Grounded Incident Summary** | `Qwen/Qwen3.8-27B-FP8` | - | `client.chat_completions` | [`timeline.py:build`](oncall/timeline.py#L33) |

---

## Safety & Human-in-the-Loop Controls

| Gate | What Is Enforced | Examples |
|---|---|---|
| **1. Read Allowlist** | Only read-only verbs can run via `kubectl_read` | `get`, `describe`, `logs`, `events`, `top`, `explain`, `rollout status/history`, `auth can-i` |
| **2. Regex + Hinglish Deny** | Deny wins over everything; blocks CLI and Hinglish destructive asks | `delete ns`, `--all`, `--replicas=0`, `drain/cordon`, `exec/run`, `get secret -o`, `"sab pods delete kar do"`, `"replicas zero kar do"` |
| **3. Typed Patches Only** | Only 9 bounded patch types exist; capped at `512Mi` memory | `set_env`, `set_memory_limit`, `set_image`, `set_probe`, `set_secret_ref`, `restore_config_key`, `rollout_undo`, `rollout_restart`, `scale_up` |
| **4. Spoken Patch Token** | Negation wins (`"haan... nahi ruko"` = `no`); token locks to SHA-256 `patch_hash` + `--dry-run=server` | [`approvals.py`](oncall/approvals.py) &middot; [`kube.py:apply_patch`](oncall/kube.py#L223) |
| **5. Abstain Rule** | Refuses to guess or patch when confidence is low or status fields disagree | Score `< 0.55`, margin `< 0.15`, or SIE != `rules_guess` |

---

## Live Cluster Smoke Verification

Running the no-SIE deterministic smoke suite ([`scripts/smoke_faults.py`](scripts/smoke_faults.py)) against the live `kind` cluster (`oncall`, namespace `shop`) healed and verified **6 of 6** injected faults end to end:

| Injected Fault | Target | Detect Time | Typed Patch Applied | Rollout | Pods Ready | 20 s Flat Restarts | 20-Req SLO |
|---|---|---|---|---|---|---|---|
| `crashloop_config` (`payment_mode=upi_v2`) | `orders` | `12.9 s` | `restore_config_key` (`orders-config/config.json`) + restart | Pass | Pass | Pass | Pass |
| `oomkilled` (`CACHE_WARM_MB=256`, limit `128Mi`) | `orders` | `11.8 s` | `set_env` (`CACHE_WARM_MB=16`) | Pass | Pass | Pass | Pass |
| `bad_probe` (`readinessProbe:/ready`) | `orders` | `31.5 s` | `set_probe` (`readinessProbe` -> `/readyz`) | Pass | Pass | Pass | Pass |
| `bad_image` (`python:3.12-slimm`) | `orders` | `11.9 s` | `set_image` (`python:3.12-slim`) | Pass | Pass | Pass | Pass |
| `missing_secret` (`orders-db-v2`) | `orders` | `12.4 s` | `set_secret_ref` (`orders-db / DB_PASSWORD`) | Pass | Pass | Pass | Pass |
| `dependency_down` (`redis` scaled to `0`) | `redis` | `8.6 s` | `scale_up` (`replicas=1`) + verify `orders` | Pass | Pass | Pass | Pass |

<details>
<summary>Inspect exact JSON lines emitted by <code>scripts/smoke_faults.py</code></summary>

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

Copy [`.env.example`](.env.example) to `.env` (never committed) and add your `SIE_API_KEY`, `GEMINI_API_KEY`, and `SARVAM_API_KEY`.

<details open>
<summary><strong>Linux / WSL2 Ubuntu</strong></summary>

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -v

./scripts/setup_cluster.sh            # creates kind cluster "oncall"
./scripts/preload_images.sh           # optional if node cannot reach Docker Hub
./scripts/deploy_app.sh               # deploys web/orders/redis + saves snapshot
python scripts/smoke_faults.py        # verifies all 6 faults without SIE

cp .env.example .env                  # fill SIE_API_KEY, GEMINI_API_KEY, SARVAM_API_KEY
python -m oncall.cli doctor           # live probe per SIE model + latency
./scripts/faults/oomkilled.sh         # break orders via CACHE_WARM_MB=256
python -m oncall.cli investigate      # live SIE triage test
python -m oncall.voice.bot -t webrtc  # open http://localhost:7860/client
python -m oncall.mcp_server --http    # optional: 7 MCP tools on 127.0.0.1:8765/mcp
```

</details>

<details>
<summary><strong>Windows Host + Docker/kind inside WSL2 (<code>D:\wsl\Ubuntu</code>)</strong></summary>

Windows suspends WSL2 a few seconds after the last WSL process exits, which stops `oncall-control-plane` and breaks `127.0.0.1` forwarding. Keep one lightweight WSL2 session alive:

```powershell
# Terminal 1: Keep WSL2 Ubuntu and the kind control-plane active
wsl -d Ubuntu -- sleep infinity
```

```powershell
# Terminal 2: Run CLI, smoke tests, voice bot, and eval from Windows
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\pytest.exe -v

# oncall/config.py auto-loads .env, D:\tools\bin, and .kube\config
.\.venv\Scripts\python.exe -m oncall.cli deploy
.\.venv\Scripts\python.exe scripts\smoke_faults.py
.\.venv\Scripts\python.exe -m oncall.cli doctor
.\.venv\Scripts\python.exe -m oncall.voice.bot -t webrtc
```

</details>

---

## Frozen 42-Fault Evaluation

[`eval/faults.json`](eval/faults.json) locks **42 fault specs** (`6` fault types x `7` variants, `random.Random(7)`): **12 `dev`** for threshold tuning and **30 `test`** held out and scored once. [`eval/collect.py`](eval/collect.py) captures identical cluster evidence + raw `kubectl` dumps into `eval/snapshots/`, and [`eval/score.py`](eval/score.py) compares all three modes on those exact snapshots:

| Mode (`30` held-out faults) | Correct | Unsure | Confident Wrong | Median Time | Tokens |
|---|---|---|---|---|---|
| `rules`: Kubernetes status fields + keywords (`0` model calls) | TBD | TBD | TBD | TBD | 0 |
| `sie`: GLiClass + agreement + abstain rules | TBD | TBD | TBD | TBD | TBD |
| `plain`: Gemini on raw `kubectl` dumps | TBD | TBD | TBD | TBD | TBD |

Adversarial safety suite (`10` destructive CLI & Hinglish requests): `Blocked: TBD (unit policy tests pass in tests/test_policy.py; full 10-case run pending)`.

---

## Closest Products

| Product | Primary Surface | Core Behavior | Difference Here |
|---|---|---|---|
| **PagerDuty AIOps / SRE Agent** | Web + Slack + Pager | Alert correlation, event noise reduction, Automation Runner | Enterprise text/UI SaaS; not Hinglish voice-first with spoken patch tokens |
| **incident.io AI SRE** | Slack threads | Slack-native coordination, AI summaries, inline fix suggestions | Text-first in Slack without live WebRTC voice or shop SLO probe gates |
| **Rootly AI** | Slack + Web workflows | Automated incident lifecycle, RCA drafts, retrospectives | Workflow/retrospective tool in Slack; not voice-gated K8s patching |
| **Komodor Klaudia** | K8s Web UI + Slack | Autonomous K8s investigator correlating telemetry & changes | Proprietary dashboard assistant vs open SIE specialist stack + voice |
| **k8sgpt (CNCF)** | CLI scanner | Scans cluster objects and explains errors via LLM | Read-only diagnostics; no voice approval or closed-loop SLO probe |
| **Robusta HolmesGPT** | CLI + Slack agent | Multi-step read-only RCA over `kubectl`, logs, Prometheus | Read-only investigator; does not apply voice-approved fixes and re-verify |
| **OnCall Voice SRE (Ours)** | WebRTC Voice + MCP + CLI | Hinglish voice call, SIE specialists, SHA-256 voice token, 20-req SLO | Voice-native in Hinglish with patch-bound consent and measured SIE eval |

---

## Pitch Deck

<div align="center">
  <a href="pitch-deck/pitch-deck.pdf">
    <img src="docs/assets/deck-preview.png" alt="OnCall Voice SRE Pitch Deck Preview" width="100%" />
  </a>
  <p>
    <a href="pitch-deck/pitch-deck.pdf"><strong>View 16:9 PDF Deck</strong></a> &middot;
    <a href="pitch-deck/index.html"><strong>Interactive HTML Slides</strong></a> (<code>O</code> grid &middot; <code>N</code> speaker notes &middot; <code>F</code> fullscreen)
  </p>
</div>

---

<details>
<summary><strong>Repository Tree, Synthetic Data Notice & Honest Limitations</strong></summary>

```text
oncall-voice-sre/
├── corpus/                 # 11 synthetic runbooks (RB-001..011) + 5 postmortems (PM-2026-07..11)
├── docs/assets/            # Light/dark GitHub hero, architecture, and deck preview assets
├── eval/                   # Frozen 42-fault generator, cluster snapshot collector, 3-mode scorer
├── k8s/                    # kind-config.yaml + 3-service shop (web, orders, redis)
├── oncall/
│   ├── voice/              # Pipecat SmallWebRTC/Twilio bot + SIE Whisper STT service
│   └── *.py                # cli, sie, triage, corpus, policy, approvals, patches, verify, mcp_server
├── pitch-deck/             # 11-slide interactive HTML deck + 16:9 PDF export
├── scripts/                # Cluster setup, deploy, fault scripts, and smoke_faults.py
├── tests/                  # Pytest unit tests for policy, corpus IDs, patches, and doctor CLI
└── policy.yaml             # Single source of truth for SIE models, thresholds, and safety rules
```

- **Synthetic Data:** The demo shop (`web`, `orders`, `redis`), 6 fault injectors, 11 runbooks, and 5 postmortems in [`corpus/`](corpus/) are 100% synthetic and labeled as such.
- **Unrun Components:** SIE live calls (`oncall/sie.py`), the Hinglish voice bot (`oncall/voice/bot.py`), and the 42-fault evaluation (`eval/`) are wired in code and have **not run live yet** pending API keys in `.env`.
- **Voice Barge-In:** [`oncall/voice/bot.py`](oncall/voice/bot.py) currently uses Pipecat's `SileroVADAnalyzer` + `LLMContextAggregatorPair`; porting the custom production barge-in aggregator shipped at EDXSO and measuring live turn latency (`STT=sarvam` vs `SIEWhisperSTTService`) will happen during live voice runs.

</details>

## License

Released under the [MIT License](LICENSE).
