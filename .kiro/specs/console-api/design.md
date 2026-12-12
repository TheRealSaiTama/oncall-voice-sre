# Design Document: Console API

## Overview

The Console API is a small, local, read-only HTTP service inside the existing Python package. It turns the backend's append-only audit log into what Neeraj's console needs: a system snapshot, the open incident, a live event stream, and replays. The frontend gets one new presentation provider that maps this data onto the presentation types it already has, so the S01 to S04 components don't change.

Three decisions shape the design:

1. **The audit log stays the only source of truth.** The agent already writes every tool call, block, approval, apply and verify to `runs/audit.jsonl`. This feature adds the missing events (incident id, investigation steps, consent states, transcript turns, verify progress) to that same log. The Console API never asks the agent for state. It reads the log. Replays, the live stream and the snapshot therefore can't disagree with what actually happened.
2. **Incident state is a pure reducer over events.** A single function `reduce(events) -> IncidentView` computes the stage, consent states, blocked requests and outcome. Live mode, replay and tests all use it, so the rule "recovered only after a matching apply" lives in one place and can be property-tested.
3. **The console is a window, not a lever.** The API has no approve, apply or kubectl-write route. Consent stays voice-only (or MCP). The only cluster-changing routes are the chaos lab's inject and reset, and they are off unless `ONCALL_CONSOLE_CHAOS=1` is set.

The design uses only the Python standard library (`http.server`, `threading`, `json`), so the backend gains no dependencies. Server-Sent Events (SSE) carry the stream because the console only needs server-to-browser updates, browsers reconnect SSE by themselves with `Last-Event-ID`, and it works over plain HTTP/1.1.

## Architecture

```mermaid
flowchart LR
  subgraph Agent["Agent process (voice bot / MCP / CLI)"]
    T[tools.py] --> AU[audit.write]
    TR[triage.py] --> AU
    AP[approvals.py] --> AU
    V[verify.py] --> AU
    B[voice/bot.py] --> AU
  end
  AU --> LOG[(runs/audit.jsonl)]
  subgraph API["Console API process (python -m oncall.console_api)"]
    TAIL[EventLog tailer] --> RED[reduce events to IncidentView]
    TAIL --> HUB[SSE hub]
    SNAP[snapshot builder] --> K[kube reads]
    SNAP --> RED
    CH[chaos routes, gated] --> CHAOS[chaos.py]
  end
  LOG --> TAIL
  HUB -->|text/event-stream| FE
  RED -->|GET /api/incident| FE
  SNAP -->|GET /api/snapshot| FE
  subgraph FE["Console (Next.js)"]
    LP[Live_Provider] --> MAP[mappers to S01-S04 presentation types]
    MAP --> UI[existing components]
  end
```

- The Console API runs as its own process: `python -m oncall.console_api`, listening on `127.0.0.1:8770` by default. It can run next to the voice bot (port 7860) and the MCP server (port 8765).
- Several processes may write the audit log: the voice bot, the MCP server, the CLI and the chaos routes. Appends are single `write()` calls of one line each, so lines don't interleave on the local file systems used here. The tailer reads complete lines only and keeps partial trailing data for the next read.
- The tailer polls the file every 200 ms. That stays inside the 1 s delivery budget of Requirement 3.1 without needing platform-specific file watchers on Windows.

## Components and Interfaces

### 1. Event emission (backend changes)

**`oncall/incident.py`** (new) holds the open-incident context for the process that runs the agent:

```python
def open_incident(alert: dict) -> str            # new Incident_ID "I" + 6 hex, writes alert_fired
def current() -> str | None
def close(outcome: str, **fields) -> None        # writes incident_closed, clears current
```

`audit.write()` reads `incident.current()` and adds `incident` to every record while an incident is open, which covers Requirement 2.2 without touching each call site. Records written with no open incident carry no `incident` field.

New or changed events, all written through `audit.write`:

| Event (`action`) | Written by | Key fields |
|---|---|---|
| `alert_fired` | `alerts.wait_for_alert`, bot on connect | `incident`, `deployment`, `why`, `since` |
| `call_started` / `call_ended` | `voice/bot.py` | `transport` / `duration_s` |
| `transcript_turn` | `voice/bot.py` turn handlers | `speaker`, `text`, `t_end` |
| `investigation_step` | `triage.investigate` | `step` (collect, classify, error_line, entities, cite, propose), `phase` (started, finished), `duration_s` |
| `diagnosis` | `triage.investigate` (extended) | adds `ranked`, `model`, `rules_guess`, `entities`, `last_change`, `citations` with scores |
| `proposal` | `approvals.propose` (renamed from `proposed`, old name still read) | `proposal`, `kind`, `text`, `why`, `patch_hash`, `created`, `expires` |
| `dry_run` | `kube.apply_patch` | `proposal`, `passed`, `error` |
| `consent_changed` | `approvals`, `tools.t_apply_fix` | `proposal`, `state`, `words`, `reason` |
| `request_refused` / `blocked` | `policy` (unchanged) | `utterance` or `command`, `reason`, `layer` |
| `apply` | `kube.apply_patch` | adds `proposal`, `patch_hash`, `ok` |
| `verify_progress` | `verify.verify` | `check` (rollout, pods_ready, restarts, slo), `done`, `of` |
| `verify` | `verify.verify` | adds `proposal` (passed in by `t_apply_fix`) |
| `incident_closed` | `tools`, `incident` | `outcome` (recovered, abstained, declined, unresolved) |

**Consent expiry.** `approvals.propose` writes `expires = created + 600`. A proposal's expiry is enforced in two places: `approvals.check_token` already refuses tokens older than 600 s, and `t_apply_fix` refuses a proposal whose state is `expired` or `declined` (Requirement 7.5). The reducer turns an `awaiting` or `unclear` proposal into `expired` when `now > expires`. The agent also writes a `consent_changed expired` event the next time any tool runs after expiry, so the log records the transition (Requirement 7.4).

**Verify binding.** `t_apply_fix` passes the proposal id into `verify()`, which records it. A standalone `verify` tool call records `proposal: null`, so it can never satisfy the recovered rule (Requirement 9.5).

### 2. Event log reader

```python
class EventLog:
    def __init__(self, path: Path, transcripts_dir: Path): ...
    def poll(self) -> list[Event]          # new complete lines since last poll, ids assigned
    def since(self, last_id: int) -> list[Event]
    def all(self) -> list[Event]
```

- **Event ids** are 1-based line numbers in `audit.jsonl`. Because the file is append-only, line numbers strictly increase and stay stable across restarts, which is what `Last-Event-ID` resume needs (Requirements 3.2 and 3.3).
- Undecodable lines are skipped with a counter, never fatal.
- Transcript turns come from `transcript_turn` events in the audit log. For calls recorded before this feature, `runs/call-*.jsonl` files are not merged, because those turns have no incident id (Requirement 2.5).

### 3. Incident reducer

```python
@dataclass(frozen=True)
class ProposalView: id, kind, text, why, patch_hash, created, expires, state, words, dry_run, applied
@dataclass(frozen=True)
class IncidentView:
    id: str; stage: str; outcome: str | None; deployment: str | None
    started: float; closed: float | None
    transcript: tuple; steps: tuple; diagnosis: dict | None
    proposals: tuple[ProposalView, ...]; blocked: tuple; applies: tuple; verifies: tuple
    recovered: bool

def reduce(events: Iterable[Event], now: float) -> dict[str, IncidentView]
def open_incident(views) -> IncidentView | None
```

Stage rules (Requirement 2.3), evaluated after each event of an incident:

| Condition | Stage |
|---|---|
| `alert_fired`, no `call_started` yet | `incoming-call` |
| `call_started` or any `investigation_step`, no `diagnosis` | `investigate` |
| `diagnosis` with `unsure` and no `proposal` | `abstained` |
| `proposal` written, consent `awaiting` and no read-out turn yet | `propose` |
| a proposal is `awaiting`, `unclear` or `blocked` after the read-out | `consent` |
| `consent_changed approved` and no `apply` yet | `apply` |
| successful `apply`, no matching healthy `verify` yet | `verify` |
| healthy `verify` with the same incident and proposal as an earlier successful `apply` | `recovered` |

`recovered` is computed only from that last row (Requirement 9.4). A healthy verify that names another proposal, has no proposal, or comes before the apply leaves `recovered` false (Requirement 9.5). An unhealthy verify after an apply keeps the stage `verify` and exposes `problems` (Requirement 9.6).

### 4. HTTP routes

All routes are `GET` except the chaos routes. Any other method or path returns 404 or 405 with a JSON error and changes nothing (Requirement 12.5).

| Method and path | Returns |
|---|---|
| `GET /api/snapshot` | services, readiness, eval summaries, recent incidents (Requirement 1) |
| `GET /api/incident` | the open `IncidentView` or `null` (Requirements 5 to 9) |
| `GET /api/incidents` | closed incidents, newest first (Requirement 11.1) |
| `GET /api/incidents/{id}` | one incident's view and its events in id order, or 404 (Requirements 11.2 and 11.4) |
| `GET /api/events` | SSE stream; honours `Last-Event-ID` and `?since=` (Requirement 3) |
| `GET /api/chaos` | scenarios and whether chaos is enabled (Requirement 10.1) |
| `POST /api/chaos/inject` | `{fault, service?, param?}`; only when enabled, no open incident, known fault and service (Requirements 10.2 to 10.5) |
| `POST /api/chaos/reset` | only when enabled (Requirement 10.2) |

**SSE format.** Each event is sent as `id: <line>\nevent: <action>\ndata: <json>\n\n`. A comment line `: keep-alive` is sent after 15 s with no event (Requirement 3.6). On connect, the server sends every event after `Last-Event-ID`. With no id, it sends the open incident's events so far (Requirements 3.3 and 3.4).

**Snapshot builder.** It reads deployments and pods once per request through the existing `kube.deployments()` and `kube.pods()`. Health is `healthy` when ready equals desired and desired is above 0, `down` when ready is 0, and `degraded` otherwise. Keys are reported as `SET` or `MISSING` only. Doctor results come from `runs/doctor.json`, which `oncall.cli doctor` will start writing. Eval summaries come from the newest `eval/results/{mode}-test-*.json` per mode. If kubectl raises, `cluster_ok` is false and `services` is empty (Requirement 1.6).

**Server.** It uses `ThreadingHTTPServer` bound to `ONCALL_CONSOLE_BIND`, default `127.0.0.1:8770` (Requirement 12.2). CORS echoes `Access-Control-Allow-Origin` only for origins in `ONCALL_CONSOLE_ORIGINS`, default `http://localhost:3000` (Requirement 12.3). Responses go through a `redact()` pass that removes any string equal to a `.env` value at least 8 characters long, as a second line of defence after the builders (Requirement 12.4).

### 5. Frontend live provider

- `frontend/src/lib/live/console-api.ts` holds a typed client for the routes above and an `EventSource` wrapper with exponential reconnect (1 s up to 10 s).
- `frontend/src/lib/live/reduce.ts` is a TypeScript port of the reducer stage rules, applied to streamed events so the screen updates without polling (Requirement 13.3). The authoritative view is re-fetched from `/api/incident` on every stage change, so the two reducers cannot drift for long.
- `frontend/src/lib/live/mappers.ts` turns an `IncidentView` and the snapshot into `StandbyConsolePresentationState`, `IncomingCallConsolePresentationState`, `InvestigationConsolePresentationState` and `ConsentConsolePresentationState` (Requirement 13.2). Labels such as the classifier name come from the data, not constants (Requirement 5.4).
- `frontend/src/lib/live/live-provider.tsx` is a React context that picks live mode when `NEXT_PUBLIC_CONSOLE_API_URL` is set (Requirement 13.1). Otherwise it uses today's local providers unchanged (Requirement 13.5). When the API is unreachable in live mode, it renders an offline banner over the standby layout with no mock data (Requirement 13.4).
- Stages without a screen yet (`apply`, `verify`, `recovered`, `abstained`) map to the consent screen with the workflow steps advanced, until Neeraj adds those screens.

## Data Models

**Event (wire and log)**

```json
{"id": 4182, "ts": "2026-12-06T14:36:25+0530", "t": 1796547985.4, "actor": "agent",
 "action": "consent_changed", "incident": "I3F9A21",
 "proposal": "PE56E0", "state": "approved", "words": "haan apply kar do"}
```

**Snapshot**

```json
{"cluster_ok": true, "namespace": "shop",
 "services": [{"name": "orders", "image": "python:3.12-slim", "desired": 2, "ready": 2,
               "pods": [{"name": "orders-fc45", "ready": true, "restarts": 0}], "health": "healthy"}],
 "keys": {"SIE_API_KEY": "SET", "GROQ_API_KEY": "SET", "GEMINI_API_KEY": "SET", "SARVAM_API_KEY": "SET"},
 "models": [{"task": "classify", "model": "fastino/GLiNER2.5-Decide", "ok": true, "ms": 420, "probed_at": 1796540000}],
 "eval": [{"mode": "sie", "split": "test", "n": 30, "correct": 27, "unsure": 3, "confident_wrong": 0,
           "median_s": 0.36, "file": "sie-test-1796536654.json"}],
 "recent_incidents": [{"id": "I3F9A21", "fault": "oomkilled", "detect_s": 10.2, "outcome": "recovered",
                       "checks": "rollout ✓ ready ✓ restarts ✓ slo 20/20"}],
 "chaos_enabled": false, "open_incident": null}
```

**IncidentView** is serialised with the same field names as the dataclass. `proposals[].expires_in_s` is `max(0, expires - now)` (Requirement 7.6).

**Consent state machine**

```mermaid
stateDiagram-v2
  [*] --> awaiting: proposal
  awaiting --> approved: yes after read-out
  awaiting --> declined: negation
  awaiting --> unclear: neither
  unclear --> approved: yes after read-out
  unclear --> declined: negation
  awaiting --> blocked: apply before read-out or answer
  blocked --> approved: yes after read-out
  blocked --> declined: negation
  awaiting --> expired: now > expires
  unclear --> expired: now > expires
  blocked --> expired: now > expires
  approved --> [*]: apply
  declined --> [*]
  expired --> [*]
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system: a formal statement about what the system should do. Properties are the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Snapshot never leaks key values
*For any* environment where the four API keys hold arbitrary strings of length 8 or more, the serialized snapshot and every other API response contain none of those strings, and each key is reported as exactly `SET` or `MISSING`.
**Validates: Requirements 1.2, 12.4**

### Property 2: Every deployment maps to exactly one service with a consistent health
*For any* list of deployment and pod objects, the snapshot contains one service per deployment, and its health is `healthy` exactly when ready equals desired and desired is above 0, `down` exactly when ready is 0, and `degraded` otherwise.
**Validates: Requirements 1.1**

### Property 3: Latest eval result per mode
*For any* set of `{mode}-test-{timestamp}.json` file names, the snapshot reports for each mode the file with the largest timestamp.
**Validates: Requirements 1.4**

### Property 4: Recent incidents are bounded and ordered
*For any* list of closed incidents, the snapshot's recent list has length `min(10, n)` and is sorted by start time, newest first. The full incident list is sorted the same way.
**Validates: Requirements 1.5, 11.1**

### Property 5: Incident ids are fresh and propagate
*For any* sequence of audit writes interleaved with alerts and closes, each alert opens an id not seen before. Every record written while that incident is open carries its id, and records written with no open incident carry none.
**Validates: Requirements 2.1, 2.2, 2.4**

### Property 6: Stages stay inside the console vocabulary
*For any* event sequence, the reducer's stage for every incident is one of `incoming-call`, `investigate`, `propose`, `consent`, `apply`, `verify`, `recovered`, `abstained`.
**Validates: Requirements 2.3**

### Property 7: Events without an incident never enter a timeline
*For any* audit log mixing records with and without `incident`, every incident timeline contains only records whose `incident` equals that timeline's id, in id order.
**Validates: Requirements 2.5, 11.2**

### Property 8: Event ids increase and resume is exact
*For any* audit file and any resume id `k`, ids are strictly increasing in file order, and `since(k)` returns exactly the events with id greater than `k`, in order, with no duplicates or gaps.
**Validates: Requirements 3.2, 3.3**

### Property 9: Transcript text round-trips unchanged
*For any* Unicode text, including Devanagari and mixed Roman and Devanagari, a `transcript_turn` written by the agent and read back by the Console API has the identical text and speaker.
**Validates: Requirements 4.2, 4.4**

### Property 10: Investigation steps are paired
*For any* investigate run with mocked SIE results, each step emits one `started` and one `finished` event in that order, with a non-negative duration on `finished`.
**Validates: Requirements 5.1**

### Property 11: Unsure without a proposal is abstained
*For any* event sequence containing a diagnosis with `unsure` true and no proposal for that incident, the reducer reports stage `abstained` and outcome not `recovered`.
**Validates: Requirements 5.3**

### Property 12: Model label comes from data
*For any* model id string in a `diagnosis` event, the incident view and the mapped consent presentation show that string.
**Validates: Requirements 5.4**

### Property 13: Expiry is exactly 600 seconds
*For any* proposal creation time, `expires - created == 600`, and `expires_in_s == max(0, expires - now)` for any `now`.
**Validates: Requirements 6.2, 7.6**

### Property 14: Consent follows the answer, negation wins
*For any* utterance answering an awaiting proposal after a read-out, the consent state is `declined` if the utterance contains a negation word in either script, else `approved` if it contains a yes word, else `unclear`.
**Validates: Requirements 7.1, 7.2**

### Property 15: No apply without a read-out first
*For any* voice-call transcript in which no agent turn describing the fix precedes the engineer's latest answer, `apply_fix` does not call the patch function, and a `consent_changed blocked` event is written.
**Validates: Requirements 7.3**

### Property 16: Expired and declined proposals can't be applied
*For any* proposal whose state is `expired` or `declined`, and any utterance, `apply_fix` returns `applied: false` and never calls the patch function. For any clock time past `expires`, an `awaiting` or `unclear` proposal is reported `expired`.
**Validates: Requirements 7.4, 7.5**

### Property 17: Blocked requests are complete and counted
*For any* sequence of refused requests during an incident, each produces one blocked record with the incident id and the exact text, and the incident's blocked count equals the number of those records.
**Validates: Requirements 8.1, 8.2**

### Property 18: Recovered requires a matching earlier apply
*For any* event sequence, an incident is `recovered` if and only if it has a healthy `verify` whose incident id and proposal id match a successful `apply` with a smaller event id. Otherwise it is not recovered, and after an unhealthy verify the failed checks are exposed.
**Validates: Requirements 9.4, 9.5, 9.6**

### Property 19: Chaos routes are gated
*For any* request to the inject or reset routes, the injector is called only when chaos is enabled, no incident is open, the fault is one of the six supported faults, and the service is one of `web`, `orders`, `redis`. Every other combination returns an error without calling it.
**Validates: Requirements 10.2, 10.3, 10.4, 10.5**

### Property 20: Only allowed origins get CORS headers
*For any* `Origin` header value, `Access-Control-Allow-Origin` is present only when the origin is in the configured list.
**Validates: Requirements 12.3**

### Property 21: Unknown routes change nothing
*For any* method and path not in the route table, the response is 404 or 405, and neither the audit log nor the chaos injector is touched.
**Validates: Requirements 12.5**

### Property 22: Live mappers produce renderable presentation states
*For any* reducer view generated from valid event sequences, the frontend mappers return objects that satisfy the existing presentation types and render without throwing.
**Validates: Requirements 13.2**

## Error Handling

- **Bad log line.** It is skipped and counted. `GET /api/snapshot` exposes `log_errors` so problems are visible instead of silent.
- **Cluster unreachable.** The snapshot returns `cluster_ok: false` and an empty services list. Incident and replay routes don't need the cluster and keep working (Requirements 1.6 and 11.3).
- **Missing doctor or eval files.** Those models show `not probed`, and eval shows an empty list.
- **SSE client gone.** A broken-pipe error removes the client from the hub without affecting others.
- **Chaos refusal.** It returns 403 when disabled, 409 when an incident is open, and 400 for an unknown fault or service, each with a reason. The cluster is never touched.
- **Unknown incident.** It returns 404 `{"error": "no such incident"}`.
- **Frontend offline.** The live provider shows an offline banner and keeps retrying with backoff. It never substitutes mock data.

## Testing Strategy

- **Property-based tests (Python, `hypothesis`, added to the `dev` extra):** Properties 1 to 21, each test running at least 100 examples and tagged with a comment of the form `# Feature: console-api, Property 18: Recovered requires a matching earlier apply`. The reducer, the event log and the route gating are pure or file-based, so they can be generated without a cluster. kubectl and SIE are replaced with fakes.
- **Property-based tests (TypeScript, `fast-check` in `frontend/`):** Property 22, using the vitest setup Neeraj already has, at least 100 runs.
- **Example tests:** snapshot with and without a doctor file, delivery within 1 s using a temporary log file, keep-alive with a fake clock, call start and end events from the bot handlers with a fake transport, dry-run pass and fail, replay with kubectl and SIE patched to raise, the route table containing no approve or apply routes, default bind `127.0.0.1`, and live versus local mode selection in the frontend.
- **Existing tests stay green:** the 33 backend tests, including the consent replays in `tests/test_consent.py`, and Neeraj's S01 to S03 component tests.
- **One live run before the demo:** inject `oomkilled`, make a voice call, and check that the console moves through every stage to `recovered`, using the audit log as the oracle.
