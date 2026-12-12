# Requirements Document

## Introduction

The OnCall Voice SRE console (Next.js app in `frontend/`, by Neeraj) has screens for standby (S01), the incoming call (S02), investigation (S03) and consent (S04, branch `feat/s04-consent-gate`). Today every screen reads hard-coded data from local presentation providers (`s01-local-provider.ts` to `s04-local-provider.ts`). The Python backend (`oncall/`) already runs the real incident, but the console can't see it: there is no Console API, and several facts the screens show are not produced anywhere.

This feature adds a local, read-only Console API to the backend and a live presentation provider to the frontend, so the console shows the real incident as it happens: alert, call, transcript, investigation progress, diagnosis or abstain, proposal, consent, blocked requests, apply, verification and recovery, plus replays of past incidents.

It also closes the backend gaps Aarjav found when reviewing the console docs:
- The backend emits no investigation-progress, diagnosis, unsure or progress events.
- Proposals don't carry a patch hash and expiry that the console can show.
- The consent states declined, unclear and expired are missing.
- A healthy verify must count only if it is for the same incident and comes after an apply.

Sources for this spec: the console's presentation types (`frontend/src/lib/presentation/console-state.ts` on `main` and `feat/s04-consent-gate`), the backend audit log (`runs/audit.jsonl`), the tool layer (`oncall/tools.py`), and Aarjav's review. Neeraj's `design.md` and `requirements.md` were shared in the team chat but are not in the repo. When they are added, this document should be reconciled with them.

Out of scope:
- Approving or applying a fix from the console. Consent stays voice-only, or MCP for text front ends.
- English subtitles or translation of transcript turns.
- Streaming audio to the console.
- Authentication for remote access. The Console API is local-only.

## Glossary

- **Console**: The Next.js web app in `frontend/` that displays the system state and the active incident.
- **Console_API**: The new HTTP service in the backend that the Console reads from. It is served locally from the same Python environment as the agent.
- **Live_Provider**: The new frontend presentation provider that builds the Console's existing presentation types from Console_API data, replacing the local providers when live mode is on.
- **Agent**: The backend tool layer (`oncall/tools.py`) and its front ends (voice bot, MCP server, CLI) that investigate and fix incidents.
- **Incident**: One episode from the alert firing until it is recovered, abstained, declined, or ends unresolved. It has one Incident_ID.
- **Incident_ID**: A stable identifier assigned when an alert fires, shared by every Event of that Incident.
- **Event**: One typed, timestamped record of something that happened in an Incident (for example `diagnosis` or `consent_changed`), delivered on the Event_Stream and persisted in the Audit_Log.
- **Event_Stream**: A Server-Sent Events endpoint of the Console_API that pushes Events in order.
- **Audit_Log**: The append-only file `runs/audit.jsonl`, the backend's source of truth for what happened.
- **Proposal**: A typed patch the Agent has proposed for an Incident, with a proposal id, kind, human-readable command, rationale, Patch_Hash and expiry.
- **Patch_Hash**: The 16-hex-character SHA-256 prefix of a Proposal's patch, as computed by `oncall/approvals.py`.
- **Consent_State**: The state of a Proposal's approval: `awaiting`, `approved`, `declined`, `unclear`, `expired`, or `blocked` (an apply was attempted before the fix was read out).
- **Read_Out**: An Agent turn on the call, after the Proposal was created, that describes the fix (the check implemented by `_spoken_consent` in `oncall/tools.py`).
- **Blocked_Request**: An engineer request, or an Agent command, refused by the policy layer (`request_refused` or `blocked` in the Audit_Log).
- **Verification**: A run of `oncall/verify.py` (rollout complete, all pods Ready, restarts flat for 20 s, 20-request SLO probe).
- **Recovered**: The terminal Incident outcome in which a healthy Verification ran for the same Incident after a successful apply of that Incident's Proposal.
- **Abstained**: The terminal Incident outcome in which the Agent was unsure and proposed no fix.
- **Chaos_Lab**: The fault injector (`oncall/chaos.py`) that breaks and resets the demo shop.
- **Demo_Namespace**: The Kubernetes namespace named in `policy.yaml` under `cluster.namespace` (`shop`).

## Requirements

### Requirement 1: System snapshot for the standby screen

**User Story:** As the on-call engineer, I want the console's standby screen to show the real state of the shop and the agent, so that I can trust what I see before an incident starts.

#### Acceptance Criteria

1. WHEN the Console requests the system snapshot, THE Console_API SHALL return every deployment in the Demo_Namespace with its name, image, desired replicas, ready replicas, per-pod readiness and restart counts, and a health status of `healthy`, `degraded` or `down`.
2. WHEN the Console requests the system snapshot, THE Console_API SHALL return, for each of `SIE_API_KEY`, `GROQ_API_KEY`, `GEMINI_API_KEY` and `SARVAM_API_KEY`, only the value `SET` or `MISSING`.
3. WHEN the Console requests the system snapshot, THE Console_API SHALL return whether the cluster is reachable and, for each SIE model task in `policy.yaml`, the primary model id with the result and time of the most recent doctor probe, or `not probed` if no probe has run.
4. WHEN the Console requests the system snapshot, THE Console_API SHALL return the most recent held-out evaluation summary for each mode found in `eval/results/` (correct, unsure, confident wrong, median seconds, and the result file name).
5. WHEN the Console requests the system snapshot, THE Console_API SHALL return up to the 10 most recent Incidents with Incident_ID, fault type, time to diagnosis, outcome, and a one-line summary of the Verification checks.
6. IF the cluster is unreachable, THEN THE Console_API SHALL still return the snapshot with the cluster marked unreachable and the deployment list empty, rather than failing the request.

### Requirement 2: One identity per incident

**User Story:** As the on-call engineer, I want every alert, call turn, diagnosis, proposal, consent answer, apply and verification tied to one incident, so that the console never mixes up two incidents.

#### Acceptance Criteria

1. WHEN an alert fires, THE Agent SHALL assign a new Incident_ID and record it in an `alert_fired` Event.
2. WHILE an Incident is open, THE Agent SHALL attach its Incident_ID to every Event it writes for that Incident, including tool calls, diagnoses, Proposals, consent answers, Blocked_Requests, applies and Verifications.
3. WHEN an Incident changes stage, THE Console_API SHALL report the stage using the Console's stage names: `incoming-call`, `investigate`, `propose`, `consent`, `apply`, `verify`, `recovered` or `abstained`.
4. WHEN an Incident reaches the outcome Recovered, Abstained, declined or unresolved, THE Agent SHALL write an `incident_closed` Event with that outcome, and THE Console_API SHALL report no open Incident until the next alert fires.
5. IF Events lack an Incident_ID because they were written before this feature, THEN THE Console_API SHALL leave them out of incident timelines instead of guessing which Incident they belong to.

### Requirement 3: Live event stream

**User Story:** As the on-call engineer, I want the console to update the moment something happens on the call, so that the screen and the conversation stay in step.

#### Acceptance Criteria

1. THE Console_API SHALL provide an Event_Stream that delivers each new Event to every connected Console within 1 second of the Event being written to the Audit_Log.
2. THE Console_API SHALL give every Event a monotonically increasing Event id and deliver Events in Event id order.
3. WHEN a Console reconnects to the Event_Stream with the id of the last Event it received, THE Console_API SHALL send every later Event before sending new ones.
4. WHEN a Console connects while an Incident is open, THE Console_API SHALL first send the open Incident's Events so far, so that the Console can rebuild the current screen.
5. THE Console_API SHALL derive every Event from the Audit_Log and call transcript files only, so that what the Console shows matches what the backend recorded.
6. WHILE no Event has been delivered for 15 seconds, THE Console_API SHALL send a keep-alive message on the Event_Stream.

### Requirement 4: Call and transcript events

**User Story:** As the on-call engineer, I want the console to show the live transcript of my call, so that I can see what the agent heard and said.

#### Acceptance Criteria

1. WHEN a voice call connects, THE Agent SHALL write a `call_started` Event with the Incident_ID and the transport (`webrtc` or `twilio`).
2. WHEN an engineer or Agent turn on the call finishes, THE Agent SHALL write a `transcript_turn` Event with the speaker (`engineer` or `agent`), the exact transcribed or spoken text, and the turn's end time.
3. WHEN a voice call disconnects, THE Agent SHALL write a `call_ended` Event with the Incident_ID and the call duration in seconds.
4. THE Agent SHALL write transcript text as UTF-8, so that Devanagari and Roman Hinglish appear unchanged in the Console.

### Requirement 5: Investigation progress and diagnosis

**User Story:** As the on-call engineer, I want to watch the investigation step by step and see the diagnosis or why the agent is unsure, so that I understand the evidence before any fix is proposed.

#### Acceptance Criteria

1. WHEN the Agent starts and finishes each investigation step (collect evidence, classify, pick error line, extract values, cite runbooks, propose), THE Agent SHALL write an `investigation_step` Event with the step name, `started` or `finished`, and the step duration in seconds when finished.
2. WHEN the Agent completes a diagnosis, THE Agent SHALL write a `diagnosis` Event with the diagnosis id, target deployment, failure type, confidence, the top three ranked failure types with scores, the classifier model id, the rules-based guess, the error line, the extracted entities, the last change, and the cited runbooks and postmortems with their scores.
3. IF the Agent is unsure, THEN THE Agent SHALL write the `diagnosis` Event with `unsure` set to true and the exact unsure reason, and the Incident stage SHALL become `abstained` when no Proposal follows.
4. THE Console_API SHALL report the classifier model id from the `diagnosis` Event, so that the Console labels the real model (for example `fastino/GLiNER2.5-Decide`) rather than a fixed name.

### Requirement 6: Proposal details

**User Story:** As the on-call engineer, I want to see exactly what fix is proposed, why, and how long the offer stands, so that I know what I'm saying yes to.

#### Acceptance Criteria

1. WHEN the Agent creates a Proposal, THE Agent SHALL write a `proposal` Event with the Incident_ID, proposal id, patch kind, the human-readable command, the rationale, the Patch_Hash, the creation time and the expiry time.
2. THE Agent SHALL set each Proposal's expiry time to 600 seconds after its creation time, matching the approval age limit enforced in `oncall/approvals.py`.
3. WHEN the server dry run for a Proposal's patch finishes, THE Agent SHALL write a `dry_run` Event with the proposal id and `passed` or `failed`, plus the error text when it failed.
4. IF investigation produced no safe fix, THEN THE Agent SHALL write no `proposal` Event, and THE Console_API SHALL report the Incident with no Proposal.

### Requirement 7: Consent states

**User Story:** As the on-call engineer, I want the console to show whether my answer was taken as yes, no, unclear or too late, so that I can tell what the agent will and won't do.

#### Acceptance Criteria

1. WHEN a Proposal is created, THE Agent SHALL set its Consent_State to `awaiting` and write a `consent_changed` Event.
2. WHEN the engineer's answer to a Proposal is interpreted, THE Agent SHALL write a `consent_changed` Event with Consent_State `approved` for an explicit yes, `declined` for a negation, or `unclear` otherwise, including the words the decision was based on.
3. IF an apply is attempted on a voice call before a Read_Out of the Proposal, or before the engineer answered after the Read_Out, THEN THE Agent SHALL refuse the apply and write a `consent_changed` Event with Consent_State `blocked` and the reason.
4. WHEN a Proposal's expiry time passes while its Consent_State is `awaiting`, `unclear` or `blocked`, THE Agent SHALL set its Consent_State to `expired` and write a `consent_changed` Event. A `blocked` Proposal is still waiting for a yes, so a refused early apply does not keep it alive past its expiry.
5. IF an apply is attempted on a Proposal whose Consent_State is `expired` or `declined`, THEN THE Agent SHALL refuse the apply.
6. WHEN the Console requests the open Incident, THE Console_API SHALL return the current Consent_State of each Proposal and the seconds remaining until its expiry.

### Requirement 8: Blocked requests

**User Story:** As the on-call engineer, I want to see every request the policy refused, so that I can confirm destructive asks never reached the cluster.

#### Acceptance Criteria

1. WHEN the policy layer refuses an engineer request or an Agent command during an Incident, THE Agent SHALL write a Blocked_Request Event with the Incident_ID, the exact request text, the decision, the reason, the layer (`deny_list`, `allowlist` or `sie_classifier`) and the time.
2. WHEN the Console requests the open Incident, THE Console_API SHALL return its Blocked_Requests in time order and their count.

### Requirement 9: Apply, verification and recovery

**User Story:** As the on-call engineer, I want the console to show the fix being applied and checked, and to call it recovered only when the checks prove it, so that "fixed" on screen means fixed in the cluster.

#### Acceptance Criteria

1. WHEN the Agent applies a Proposal, THE Agent SHALL write an `apply` Event with the Incident_ID, proposal id, Patch_Hash and whether every command succeeded.
2. WHILE a Verification runs, THE Agent SHALL write `verify_progress` Events for rollout complete, pods Ready, the restart window (seconds elapsed out of 20) and the SLO probe (requests sent out of 20).
3. WHEN a Verification finishes, THE Agent SHALL write a `verify` Event with the Incident_ID, the proposal id it verifies, each check's result, the SLO success rate and p95 latency, and the overall healthy result.
4. THE Console_API SHALL mark an Incident Recovered only when a healthy `verify` Event has the same Incident_ID and proposal id as a successful `apply` Event that came before it.
5. IF a healthy Verification belongs to a different Incident, runs before any successful apply, or names a different proposal, THEN THE Console_API SHALL NOT mark the Incident Recovered.
6. IF a Verification after an apply is not healthy, THEN THE Console_API SHALL report the failed checks and the problem list, and the Incident SHALL stay open.

### Requirement 10: Chaos lab controls

**User Story:** As the person running the demo, I want to break and reset the shop from the console, so that I can start a scenario without a terminal.

#### Acceptance Criteria

1. WHEN the Console requests the chaos scenarios, THE Console_API SHALL return the fault types supported by the Chaos_Lab with their default target service.
2. WHERE chaos controls are enabled by the environment variable `ONCALL_CONSOLE_CHAOS=1`, THE Console_API SHALL accept requests to inject one supported fault into the Demo_Namespace or to reset the shop.
3. IF chaos controls are not enabled, THEN THE Console_API SHALL refuse inject and reset requests with a clear error.
4. IF an inject request names an unsupported fault or a service outside the Demo_Namespace's shop services, THEN THE Console_API SHALL refuse it without changing the cluster.
5. IF an Incident is open, THEN THE Console_API SHALL refuse inject requests, so that two faults never overlap in one Incident.
6. WHEN the Console_API runs an inject or reset, THE Console_API SHALL write it to the Audit_Log with the actor `console`.

### Requirement 11: Incident replay

**User Story:** As a judge or teammate, I want to replay a past incident on the console, so that I can see exactly what happened without a live cluster.

#### Acceptance Criteria

1. WHEN the Console requests the incident list, THE Console_API SHALL return the closed Incidents in reverse time order with Incident_ID, fault type, start time, outcome and duration.
2. WHEN the Console requests one Incident's timeline, THE Console_API SHALL return all of its Events in Event id order, including transcript turns.
3. THE Console_API SHALL build replays only from the Audit_Log and call transcript files, without contacting the cluster or any model.
4. IF the requested Incident_ID does not exist, THEN THE Console_API SHALL return a not-found error.

### Requirement 12: Safety and privacy of the Console API

**User Story:** As the owner of the cluster, I want the console to be a window and not a lever, so that adding it creates no new way to change the cluster or leak secrets.

#### Acceptance Criteria

1. THE Console_API SHALL NOT provide any endpoint that approves a Proposal, applies a patch, or runs a kubectl command other than the reads it needs for the snapshot.
2. THE Console_API SHALL listen only on the loopback interface (127.0.0.1) unless the operator sets a different bind address explicitly.
3. THE Console_API SHALL accept browser requests only from the origins listed in its configuration, defaulting to `http://localhost:3000`.
4. THE Console_API SHALL NOT include API key values, Kubernetes Secret values, or the contents of `.env` in any response or Event.
5. IF a request targets an unknown endpoint or uses a method an endpoint does not accept, THEN THE Console_API SHALL return an error and change nothing.

### Requirement 13: Live mode in the console

**User Story:** As a frontend developer, I want the existing screens to switch from mock data to the Console API without being rewritten, so that the S01 to S04 components keep working.

#### Acceptance Criteria

1. WHERE live mode is enabled by the frontend environment variable `NEXT_PUBLIC_CONSOLE_API_URL`, THE Console SHALL read its state through the Live_Provider instead of the local providers.
2. THE Live_Provider SHALL produce the presentation types already defined in `console-state.ts` (`StandbyConsolePresentationState`, `IncomingCallConsolePresentationState`, `InvestigationConsolePresentationState`, `ConsentConsolePresentationState`), so that the existing components render unchanged.
3. WHEN the Incident stage changes on the Event_Stream, THE Console SHALL show the screen for that stage without a page reload.
4. IF the Console_API is unreachable in live mode, THEN THE Console SHALL show that the backend is offline and SHALL NOT fall back to mock data silently.
5. WHERE live mode is not enabled, THE Console SHALL keep using the local providers exactly as today.
