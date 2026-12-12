"""Fold audit events into one view per incident. Pure functions, standard library only.

The console's stage, consent states, blocked requests and the recovered flag all come from here, for live mode,
replays and tests alike (design section 3). Events are the dicts EventLog returns: "id" is the line number, the
writer's own record id is "audit_id". Events with no "incident" are ignored (Requirement 2.5).
"""
from __future__ import annotations

import copy
from dataclasses import asdict, dataclass
from typing import Any, Iterable

STAGES = ("incoming-call", "investigate", "propose", "consent", "apply", "verify", "recovered", "abstained")
TTL_S = 600                                   # approvals.TTL_S; not imported, so this module stays dependency-free
EXPIRABLE = ("awaiting", "unclear", "blocked")
EXPIRED_REASON = "no explicit yes within 10 minutes"
_META = {"id", "ts", "t", "actor", "action", "incident", "audit_id"}


@dataclass(frozen=True)
class ProposalView:
    id: str
    kind: str | None
    text: str | None
    why: str | None
    patch_hash: str | None
    created: float
    expires: float
    expires_in_s: float
    state: str
    words: str | None
    reason: str | None
    dry_run: dict | None                      # {"passed", "error", "skipped"} of the latest dry run, or None
    applied: bool                             # a successful apply of this proposal was recorded

    def to_dict(self) -> dict:
        return _plain(asdict(self))


@dataclass(frozen=True)
class IncidentView:
    id: str
    stage: str
    outcome: str | None
    deployment: str | None
    started: float | None
    closed: float | None
    transcript: tuple                         # {"speaker", "text", "t_end"}
    steps: tuple                              # {"step", "started", "finished", "duration_s", "error"}
    diagnosis: dict | None
    proposals: tuple[ProposalView, ...]
    blocked: tuple                            # {"action", "text", "reason", "layer", "t"}, time order
    blocked_count: int
    applies: tuple                            # {"id", "proposal", "patch_hash", "ok", "t"}
    verifies: tuple                           # {"id", "proposal", "deployment", "healthy", "checks", "slo", "problems", "t"}
    verify_progress: dict                     # check -> latest {"check", "done", "of", "proposal", "t"}
    recovered: bool
    problems: tuple                           # from the latest verify after an apply, when it was not healthy
    failed_checks: tuple                      # names of that verify's failed checks
    call: dict | None                         # {"started", "ended", "duration_s", "transport"}

    def to_dict(self) -> dict:
        return _plain(asdict(self))


def _plain(x: Any) -> Any:
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    return x


def _eid(ev: dict) -> int:
    i = ev.get("id")
    return i if isinstance(i, int) and not isinstance(i, bool) else 0


class _Acc:
    """Running state of one incident while its events are folded in id order."""

    def __init__(self, iid: str):
        self.iid = iid
        self.stage = "incoming-call"
        self.first_t: float | None = None
        self.alert: dict | None = None
        self.call: dict | None = None
        self.transcript: list[dict] = []
        self.steps: list[dict] = []
        self.last_step_id = 0
        self.diagnosis: dict | None = None
        self.diagnosis_deployment: str | None = None
        self.last_diag_id = 0
        self.proposals: dict[str, dict] = {}  # insertion order = creation order
        self.blocked: list[dict] = []
        self.applies: list[dict] = []
        self.ok_applied: set[str] = set()     # proposal ids with a successful apply so far
        self.verifies: list[dict] = []
        self.progress: dict[str, dict] = {}
        self.recovered = False
        self.closed: dict | None = None

    def add(self, ev: dict) -> None:
        a, t, eid = ev.get("action"), ev.get("t"), _eid(ev)
        if self.first_t is None and t is not None:
            self.first_t = t
        if a == "alert_fired":
            if self.alert is None:
                self.alert = ev
        elif a == "call_started":
            self.call = {"started": t, "ended": None, "duration_s": None, "transport": ev.get("transport")}
        elif a == "call_ended":
            if self.call is None:
                self.call = {"started": None, "ended": None, "duration_s": None, "transport": None}
            self.call["ended"] = t
            self.call["duration_s"] = ev.get("duration_s")
        elif a == "transcript_turn":
            self.transcript.append({"speaker": ev.get("speaker") or ev.get("actor"), "text": ev.get("text"),
                                    "t_end": ev.get("t_end", t)})
        elif a == "investigation_step":
            self._step(ev, t)
            self.last_step_id = eid
        elif a == "diagnosis":
            d = {"id": ev.get("diagnosis")}
            d.update({k: copy.deepcopy(v) for k, v in ev.items() if k not in _META and k != "diagnosis"})
            d.setdefault("model", None)
            d["t"] = t
            self.diagnosis = d
            self.diagnosis_deployment = ev.get("deployment")
            self.last_diag_id = eid
        elif a in ("proposal", "proposed"):   # "proposed" is the pre-console name, with no expiry fields
            pid = ev.get("proposal")
            if pid:
                created = ev.get("created", t)
                expires = ev.get("expires")
                if expires is None and created is not None:
                    expires = created + TTL_S
                self.proposals[pid] = {"id": pid, "kind": ev.get("kind"), "text": ev.get("text"),
                                       "why": ev.get("why"), "patch_hash": ev.get("patch_hash"),
                                       "created": created, "expires": expires, "state": "awaiting",
                                       "words": None, "reason": None, "dry_run": None, "applied": False, "_eid": eid}
        elif a == "consent_changed":
            p = self.proposals.get(ev.get("proposal"))
            if p is not None and ev.get("state"):
                p["state"], p["words"], p["reason"] = ev["state"], ev.get("words"), ev.get("reason")
        elif a == "dry_run":
            p = self.proposals.get(ev.get("proposal"))
            if p is not None:
                p["dry_run"] = {"passed": ev.get("passed") is True, "error": ev.get("error"),
                                "skipped": ev.get("skipped") is True}
        elif a == "apply":
            ok = ev.get("ok") is True
            pid = ev.get("proposal")
            self.applies.append({"id": eid, "proposal": pid, "patch_hash": ev.get("patch_hash"), "ok": ok, "t": t})
            if ok and pid:
                self.ok_applied.add(pid)
                if pid in self.proposals:
                    self.proposals[pid]["applied"] = True
        elif a == "verify_progress":
            check = ev.get("check")
            if check:
                self.progress[check] = {"check": check, "done": ev.get("done"), "of": ev.get("of"),
                                        "proposal": ev.get("proposal"), "t": t}
        elif a == "verify":
            healthy = ev.get("healthy") is True
            pid = ev.get("proposal")
            self.verifies.append({"id": eid, "proposal": pid, "deployment": ev.get("deployment"), "healthy": healthy,
                                  "checks": copy.deepcopy(ev.get("checks") or {}), "slo": copy.deepcopy(ev.get("slo")),
                                  "problems": list(ev.get("problems") or []), "t": t})
            # Requirement 9.4: same incident (we only see this incident's events), and a proposal that already had
            # a successful apply. Applies are folded in id order, so every one in ok_applied has a smaller id.
            if healthy and pid and pid in self.ok_applied:
                self.recovered = True
        elif a in ("request_refused", "blocked"):
            text = ev.get("utterance") if ev.get("utterance") is not None else ev.get("command")
            self.blocked.append({"action": a, "text": text, "reason": ev.get("reason"), "layer": ev.get("layer"),
                                 "t": t})
        elif a == "incident_closed":
            self.closed = {"outcome": ev.get("outcome"), "t": t}
        s = self._stage()
        if s is not None:
            self.stage = s

    def _step(self, ev: dict, t) -> None:
        name, phase = ev.get("step"), ev.get("phase")
        if phase == "finished":
            open_ = next((s for s in reversed(self.steps) if s["step"] == name and s["finished"] is None), None)
            if open_ is None:
                open_ = {"step": name, "started": None, "finished": None, "duration_s": None, "error": False}
                self.steps.append(open_)
            open_["finished"] = t
            open_["duration_s"] = ev.get("duration_s")
            open_["error"] = ev.get("error") is True
        else:
            self.steps.append({"step": name, "started": t, "finished": None, "duration_s": None, "error": False})

    def _current_proposal(self) -> dict | None:
        """The newest proposal of the newest investigation round (made after the latest diagnosis, if any)."""
        cands = [p for p in self.proposals.values() if p["_eid"] > self.last_diag_id or not self.diagnosis]
        return cands[-1] if cands else None

    def _read_out(self, p: dict) -> bool:
        created = p["created"]
        return any(turn["speaker"] == "agent" and isinstance(turn["t_end"], (int, float)) and created is not None
                   and turn["t_end"] >= created for turn in self.transcript)

    def _stage(self) -> str | None:
        """The design's stage table, most advanced row first. None means no row matches: keep the last stage
        (a declined or expired proposal, or a closed incident, stays where it was)."""
        if self.recovered:
            return "recovered"
        if self.last_step_id > self.last_diag_id:
            return "investigate"
        p = self._current_proposal()
        if p is not None:
            if p["applied"]:
                return "verify"
            if p["state"] == "approved":
                return "apply"
            if p["state"] in EXPIRABLE:
                return "consent" if self._read_out(p) else "propose"
            return None
        if self.diagnosis is not None:
            return "abstained" if self.diagnosis.get("unsure") else None
        if self.call is not None or self.steps:
            return "investigate"
        if self.alert is not None:
            return "incoming-call"
        return None

    def view(self, now: float) -> IncidentView:
        proposals = tuple(self._proposal_view(p, now) for p in self.proposals.values())
        problems, failed = (), ()
        ok_ids = [a["id"] for a in self.applies if a["ok"]]
        after = [v for v in self.verifies if ok_ids and v["id"] > min(ok_ids)]
        if after and not after[-1]["healthy"]:
            problems = tuple(after[-1]["problems"])
            failed = tuple(k for k, v in after[-1]["checks"].items() if v is not True)
        alert = self.alert or {}
        return IncidentView(
            id=self.iid, stage=self.stage, outcome=(self.closed or {}).get("outcome"),
            deployment=alert.get("deployment") or self.diagnosis_deployment,
            started=alert.get("t", self.first_t), closed=(self.closed or {}).get("t"),
            transcript=tuple(dict(x) for x in self.transcript), steps=tuple(dict(x) for x in self.steps),
            diagnosis=copy.deepcopy(self.diagnosis), proposals=proposals,
            blocked=tuple(dict(x) for x in self.blocked), blocked_count=len(self.blocked),
            applies=tuple(dict(x) for x in self.applies), verifies=tuple(copy.deepcopy(x) for x in self.verifies),
            verify_progress={k: dict(v) for k, v in self.progress.items()}, recovered=self.recovered,
            problems=problems, failed_checks=failed, call=dict(self.call) if self.call else None)

    @staticmethod
    def _proposal_view(p: dict, now: float) -> ProposalView:
        state, reason = p["state"], p["reason"]
        expires = p["expires"]
        if state in EXPIRABLE and expires is not None and now > expires:   # Requirement 7.4, blocked included
            state, reason = "expired", EXPIRED_REASON
        return ProposalView(id=p["id"], kind=p["kind"], text=p["text"], why=p["why"], patch_hash=p["patch_hash"],
                            created=p["created"], expires=expires,
                            expires_in_s=max(0, expires - now) if expires is not None else 0,
                            state=state, words=p["words"], reason=reason,
                            dry_run=dict(p["dry_run"]) if p["dry_run"] else None, applied=p["applied"])


def reduce(events: Iterable[dict], now: float) -> dict[str, IncidentView]:
    """One IncidentView per incident id. Events without an incident never enter any view."""
    by_incident: dict[str, list[dict]] = {}
    for ev in events:
        iid = ev.get("incident") if isinstance(ev, dict) else None
        if isinstance(iid, str) and iid:
            by_incident.setdefault(iid, []).append(ev)
    views = {}
    for iid, evs in by_incident.items():
        acc = _Acc(iid)
        for ev in sorted(evs, key=_eid):      # stable, so equal or missing ids keep their input order
            acc.add(ev)
        views[iid] = acc.view(now)
    return views


def open_incident(views) -> IncidentView | None:
    """The incident with no incident_closed; the latest started one if there are several."""
    vs = views.values() if isinstance(views, dict) else views
    open_ = [v for v in vs if v.closed is None]
    return max(open_, key=lambda v: v.started if v.started is not None else float("-inf"), default=None)
