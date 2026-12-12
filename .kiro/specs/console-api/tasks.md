# Implementation Plan: Console API

## Overview

Build bottom-up: incident identity and new events in the agent first, then the pure event log and reducer, then the HTTP layer, then the frontend live provider. Each step ends with its tests, so the 33 existing backend tests and Neeraj's frontend tests stay green throughout. Python uses the standard library plus `hypothesis` for property tests. The frontend adds `fast-check`.

## Tasks

- [x] 1. Add incident identity to the audit log
  - [x] 1.1 Create `oncall/incident.py` with `open_incident`, `current` and `close`, and make `audit.write` add `incident` while one is open
    - `open_incident` writes `alert_fired` with a new id ("I" + 6 hex); `close` writes `incident_closed` with the outcome
    - Call `open_incident` from `alerts.wait_for_alert` and from the voice bot when it starts with a firing alert
    - _Requirements: 2.1, 2.2, 2.4_
  - [ ]* 1.2 Write property test for incident id freshness and propagation
    - **Property 5: Incident ids are fresh and propagate**
    - **Validates: Requirements 2.1, 2.2, 2.4**
  - [x] 1.3 Add `hypothesis` to the `dev` extra in `pyproject.toml`
    - _Requirements: 2.1_

- [x] 2. Emit the missing agent events
  - [x] 2.1 Emit `investigation_step` events around each step of `triage.investigate`, and extend the `diagnosis` event with ranked types, model id, rules guess, entities, last change and cited scores
    - _Requirements: 5.1, 5.2, 5.3_
  - [ ]* 2.2 Write property test for paired investigation steps
    - **Property 10: Investigation steps are paired**
    - **Validates: Requirements 5.1**
  - [x] 2.3 Write the `proposal` event with `patch_hash`, `created` and `expires = created + 600`, plus `consent_changed awaiting`
    - Keep reading the old `proposed` action name for existing logs
    - _Requirements: 6.1, 6.2, 6.4, 7.1_
  - [ ]* 2.4 Write property test for proposal expiry
    - **Property 13: Expiry is exactly 600 seconds**
    - **Validates: Requirements 6.2, 7.6**
  - [x] 2.5 Write `consent_changed` (approved, declined, unclear, blocked, expired) from `approvals` and `tools.t_apply_fix`, and refuse apply for `expired` or `declined` proposals
    - _Requirements: 7.2, 7.3, 7.4, 7.5_
  - [ ]* 2.6 Write property tests for consent transitions
    - **Property 14: Consent follows the answer, negation wins**
    - **Property 15: No apply without a read-out first**
    - **Property 16: Expired and declined proposals can't be applied**
    - **Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5**
  - [x] 2.7 Emit `dry_run` from `kube.apply_patch`, add `proposal`, `patch_hash` and `ok` to `apply`, and emit `verify_progress` plus the proposal id from `verify.verify`
    - `t_apply_fix` passes the proposal id into `verify()`; a standalone `verify` tool call records `proposal: null`
    - Write `incident_closed` when verify is healthy (recovered), on decline, and on an unsure diagnosis with no proposal (abstained)
    - _Requirements: 6.3, 9.1, 9.2, 9.3_
  - [x] 2.8 Emit `call_started`, `transcript_turn` and `call_ended` from `voice/bot.py`
    - _Requirements: 4.1, 4.2, 4.3, 4.4_
  - [ ]* 2.9 Write property test for transcript round-trip
    - **Property 9: Transcript text round-trips unchanged**
    - **Validates: Requirements 4.2, 4.4**
  - [x] 2.10 Make `oncall.cli doctor` write its result to `runs/doctor.json`
    - _Requirements: 1.3_

- [-] 3. Checkpoint: backend events
  - Run `pytest -v` and make sure every existing and new test passes; ask the user if questions arise.

- [ ] 4. Build the event log reader and the incident reducer
  - [~] 4.1 Create `oncall/console/events.py` with `EventLog` (line-number ids, partial-line safe tailing, skipped-line counter)
    - _Requirements: 3.2, 3.3, 3.5_
  - [ ]* 4.2 Write property test for event ids and resume
    - **Property 8: Event ids increase and resume is exact**
    - **Validates: Requirements 3.2, 3.3**
  - [~] 4.3 Create `oncall/console/reducer.py` with `reduce(events, now)` and `open_incident(views)`, using the stage table in the design
    - _Requirements: 2.3, 2.5, 5.3, 5.4, 7.6, 8.2, 9.4, 9.5, 9.6_
  - [ ]* 4.4 Write property tests for the reducer
    - **Property 6: Stages stay inside the console vocabulary**
    - **Property 7: Events without an incident never enter a timeline**
    - **Property 11: Unsure without a proposal is abstained**
    - **Property 12: Model label comes from data**
    - **Property 17: Blocked requests are complete and counted**
    - **Property 18: Recovered requires a matching earlier apply**
    - **Validates: Requirements 2.3, 2.5, 5.3, 5.4, 8.1, 8.2, 9.4, 9.5, 9.6, 11.2**

- [ ] 5. Build the snapshot
  - [~] 5.1 Create `oncall/console/snapshot.py`: services with health, keys as SET/MISSING, doctor models, newest eval per mode, up to 10 recent incidents, and `cluster_ok: false` with empty services when kubectl fails
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6_
  - [ ]* 5.2 Write property tests for the snapshot
    - **Property 1: Snapshot never leaks key values**
    - **Property 2: Every deployment maps to exactly one service with a consistent health**
    - **Property 3: Latest eval result per mode**
    - **Property 4: Recent incidents are bounded and ordered**
    - **Validates: Requirements 1.1, 1.2, 1.4, 1.5, 11.1, 12.4**

- [ ] 6. Build the HTTP server
  - [~] 6.1 Create `oncall/console_api.py` (`python -m oncall.console_api`): `ThreadingHTTPServer` on `127.0.0.1:8770`, the GET routes from the design, a JSON error for every other method or path, the CORS allowlist, and a `redact()` pass on every response
    - _Requirements: 11.1, 11.2, 11.3, 11.4, 12.1, 12.2, 12.3, 12.4, 12.5_
  - [~] 6.2 Add the SSE hub on `GET /api/events`: `Last-Event-ID` and `?since=` resume, the open incident's events on a fresh connect, a keep-alive after 15 s idle, and a 200 ms tail poll
    - _Requirements: 3.1, 3.3, 3.4, 3.6_
  - [~] 6.3 Add the chaos routes, gated by `ONCALL_CONSOLE_CHAOS=1`, refusing during an open incident and for unknown faults or services, audited with actor `console`
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6_
  - [ ]* 6.4 Write property tests for the HTTP layer
    - **Property 19: Chaos routes are gated**
    - **Property 20: Only allowed origins get CORS headers**
    - **Property 21: Unknown routes change nothing**
    - **Validates: Requirements 10.2, 10.3, 10.4, 10.5, 12.3, 12.5**
  - [ ]* 6.5 Write example tests: delivery within 1 s on a temp log, keep-alive with a fake clock, a route table with no approve or apply routes, default bind on loopback, and replay with kubectl and SIE patched to raise
    - _Requirements: 3.1, 3.6, 11.3, 12.1, 12.2_

- [~] 7. Checkpoint: API
  - Run `pytest -v`, start `python -m oncall.console_api`, and `curl` `/api/snapshot` and `/api/events`; ask the user if questions arise.

- [ ] 8. Add the frontend live provider
  - [~] 8.1 Create `frontend/src/lib/live/console-api.ts` (typed client and `EventSource` wrapper with 1 s to 10 s backoff) and `reduce.ts` (TypeScript port of the stage rules)
    - _Requirements: 13.1, 13.3_
  - [~] 8.2 Create `frontend/src/lib/live/mappers.ts` that builds the existing S01 to S04 presentation states from the snapshot and incident view, using model labels from the data
    - _Requirements: 5.4, 13.2_
  - [ ]* 8.3 Write property test for the mappers with fast-check
    - **Property 22: Live mappers produce renderable presentation states**
    - **Validates: Requirements 13.2**
  - [~] 8.4 Create `frontend/src/lib/live/live-provider.tsx` and switch `page.tsx` to it: live mode when `NEXT_PUBLIC_CONSOLE_API_URL` is set, an offline banner when unreachable, and the local providers otherwise
    - _Requirements: 13.1, 13.3, 13.4, 13.5_
  - [ ]* 8.5 Write component tests for live versus local mode and the offline banner
    - _Requirements: 13.1, 13.4, 13.5_

- [~] 9. Final checkpoint: end to end
  - Run every backend and frontend test. Then inject `oomkilled`, make one voice call with the console open in live mode, and check that the console moves through every stage to recovered, with the audit log as the oracle; ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional tests and can be skipped for a faster first version.
- Each task lists the requirements it covers, so progress can be traced back to the spec.
- Properties are tested with `hypothesis` in Python and `fast-check` in TypeScript, each running at least 100 examples.
- Merge Neeraj's `feat/s04-consent-gate` before task 8, so the mappers target the consent presentation types.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.3"] },
    { "id": 1, "tasks": ["1.2", "2.1", "2.3", "2.8", "2.10"] },
    { "id": 2, "tasks": ["2.2", "2.4", "2.5", "2.7", "2.9"] },
    { "id": 3, "tasks": ["2.6"] },
    { "id": 4, "tasks": ["3"] },
    { "id": 5, "tasks": ["4.1"] },
    { "id": 6, "tasks": ["4.2", "4.3"] },
    { "id": 7, "tasks": ["4.4", "5.1"] },
    { "id": 8, "tasks": ["5.2", "6.1"] },
    { "id": 9, "tasks": ["6.2", "6.3"] },
    { "id": 10, "tasks": ["6.4", "6.5"] },
    { "id": 11, "tasks": ["7"] },
    { "id": 12, "tasks": ["8.1"] },
    { "id": 13, "tasks": ["8.2"] },
    { "id": 14, "tasks": ["8.3", "8.4"] },
    { "id": 15, "tasks": ["8.5"] },
    { "id": 16, "tasks": ["9"] }
  ]
}
```
