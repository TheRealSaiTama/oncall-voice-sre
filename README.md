- **Workflow:** An alert fires at night on a Kubernetes service. Today the on-call engineer wakes up, opens a laptop, runs kubectl get/describe/logs, hunts for the runbook, guesses the fix and hopes it worked.
- **Input:** A live kind cluster running a 3-service shop (web, orders, redis), its pods, events, logs, rollout history and config, 11 runbooks and 5 past postmortems (synthetic), and the engineer's voice in Hinglish over a browser WebRTC call.
- **Action:** The agent calls the engineer, investigates with read-only kubectl tools, classifies the failure, quotes the error line, the limit or image and the last change, cites the matching runbook, reads a typed fix aloud, applies it only after a spoken yes, and refuses destructive asks like "sab pods delete kar do".
- **Proof:** A fix counts only when Python sees the rollout complete, every pod Ready, restart counts flat for 20 s and the SLO probe (20 requests through the front door, 95% success, p95 under 500 ms) pass. Triage accuracy on a frozen 30-fault test set: TBD (not run yet).

Superlinked has permission to republish this project as an example.

# On-call Voice SRE Agent

Infer-a-Thon with Superlinked (Geek Room), Track 2: Agentic Engineering. Solo project by Keshav.

## Status, honestly (Sat 5 Dec 2026)

| Part | State |
|---|---|
| `kind` cluster, demo shop, 6 fault injectors, reset | built and verified on local `kind` (`D:\wsl\Ubuntu` + Windows `.venv`) |
| Tool layer: read allowlist, deny list, typed patches, approval bound to the exact patch, server dry run, audit log | built, tested (`pytest`: 7 passed) |
| Verify until healthy (rollout, Ready, restarts, SLO probe) | built and verified (`smoke_faults.py`: 6 of 6 healed and verified) |
| SIE calls (classify, rerank, extract, embed, guard, Whisper) | written, NOT run live yet (no key at time of writing) |
| Voice bot (Pipecat SmallWebRTC, Gemini planner, Sarvam TTS) | written, NOT run yet |
| MCP server (mcp 2.x) | built, lists 7 tools |
| Eval (42 frozen faults, rules vs SIE vs plain LLM) | written, NOT run. All numbers TBD |

## SIE models and where they are used

| Job | SIE model | Code |
|---|---|---|
| Engineer's speech to text (per utterance) and the post-call transcript | `openai/whisper-large-v3-turbo` | `oncall/voice/sie_whisper_stt.py`, `oncall/sie.py:transcribe` |
| Failure type from logs + events, with an abstain rule | `knowledgator/gliclass-instruct-large-v1.0` (fallback `gliclass-base-v1.0`) | `oncall/triage.py:investigate` |
| Which log or event line explains the failure | `Qwen/Qwen3-Reranker-0.6B` (fallback `BAAI/bge-reranker-v2-m3`) | `oncall/triage.py` |
| Pull config key, memory size, image, secret, host:port from that line | `urchade/gliner_multi-v2.1` | `oncall/triage.py` |
| Runbook and postmortem retrieval | `BAAI/bge-m3` then `Qwen/Qwen3-Reranker-0.6B` | `oncall/corpus.py` |
| Second safety net on requested actions | GLiClass (same as above), can only make a verdict stricter | `oncall/policy.py` |
| Content guard on generated text | `Qwen/Qwen3Guard-Gen-4B` (fallback `fastino/gliguard-LLMGuardrails-300M`) | `oncall/sie.py:guard` |
| Incident summary from audit facts | `Qwen/Qwen3.8-27B-FP8` | `oncall/timeline.py` |

The planner and the voice are Gemini (frontier LLM) through Pipecat. Decisions about what may run are plain code.

## Safety

- Allowed reads: get, describe, logs, events, top, rollout status/history, auth can-i.
- Writes: only typed patches (set env, memory limit, image, probe path, secret ref, restore config key, rollout undo/restart, scale up), each needing a spoken yes for that exact patch, then a server dry run.
- Blocked always: delete namespace, delete pods or objects, mass delete, scale to 0, drain/cordon, force push, exec/run, printing secret values, free-form apply/patch. Hinglish phrases too ("sab pods delete kar do").
- Every tool call, block, approval, apply and verify goes to `runs/audit.jsonl`.

## Run it

**Linux / inside WSL2 Ubuntu:**

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e .
./scripts/setup_cluster.sh            # kind cluster "oncall" (nftables proxy mode)
./scripts/preload_images.sh           # only if the kind node cannot reach Docker Hub
./scripts/deploy_app.sh               # shop + last-good snapshot
python scripts/smoke_faults.py        # no-SIE smoke: inject, heal, verify all 6 faults
cp .env.example .env                  # SIE_API_KEY, GEMINI_API_KEY, SARVAM_API_KEY
./scripts/faults/oomkilled.sh         # break something
python -m oncall.voice.bot -t webrtc  # open http://localhost:7860/client and talk
python -m oncall.mcp_server --http    # optional: same tools over MCP
```

**Windows (Docker + `kind` inside WSL2 on `D:\wsl\Ubuntu`):**

Windows automatically suspends WSL2 a few seconds after the last WSL process exits, which stops the `oncall-control-plane` container and makes `kubectl` fail with connection refused on `127.0.0.1`. Keep one WSL2 session alive while running the cluster:

```powershell
# Terminal 1 (keep WSL2 and kind active)
wsl -d Ubuntu -- sleep infinity

# Terminal 2 (Windows PowerShell; config.py auto-wires D:\tools\bin and .kube\config)
.\.venv\Scripts\python.exe -m oncall.cli deploy
.\.venv\Scripts\python.exe scripts\smoke_faults.py
.\.venv\Scripts\python.exe -m oncall.cli doctor
```

Eval: `python eval/collect.py test` (real cluster, about 1.5 min per fault), then `python eval/score.py --mode rules|sie|plain`.

## Results

| Mode (30 held-out faults) | Correct | Unsure | Confident wrong | Median time | Tokens |
|---|---|---|---|---|---|
| Rules only (no model) | TBD | TBD | TBD | TBD | 0 |
| SIE triage | TBD | TBD | TBD | TBD | TBD |
| Plain Gemini on raw kubectl | TBD | TBD | TBD | TBD | TBD |

## Closest products (to verify before submission)

PagerDuty AIOps / Copilot, incident.io AI SRE, Rootly AI, Komodor Klaudia, k8sgpt, Robusta HolmesGPT. Claimed difference, to be checked against their docs: voice-first on-call in Hinglish, approval by voice bound to one typed patch, and verify-until-healthy with an SLO probe before closing.

## Data

The shop, the faults and every runbook and postmortem in `corpus/` are synthetic and say so.

## License

MIT
