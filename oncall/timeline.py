"""Incident timeline after the call: times and actions come only from the audit log (facts), the call transcript
adds what people said. SIE Qwen3.8 writes a 3 sentence summary from those facts only."""
from __future__ import annotations

import json, time
from pathlib import Path
from . import audit
from .config import RUNS

KEEP = {"inject", "alert_fired", "call_started", "diagnosis", "proposal", "proposed", "approval_answer", "request_refused", "blocked",
        "apply", "verify", "call_ended"}


def build(since: float, call_file: Path | None = None, sie=None) -> dict:
    rows = [r for r in audit.read(since) if r["action"] in KEEP]
    events = [{"t": r["t"], "time": time.strftime("%H:%M:%S", time.localtime(r["t"])), "who": r["actor"], "what": r["action"],
               "detail": {k: r.get(k) for k in ("fault", "why", "failure_type", "error_line", "text", "utterance", "verdict",
                                               "reason", "healthy", "checks") if r.get(k) is not None}} for r in rows]
    if call_file and call_file.exists():
        for l in call_file.read_text().splitlines():
            c = json.loads(l)
            events.append({"t": c["t"], "time": time.strftime("%H:%M:%S", time.localtime(c["t"])), "who": c["role"], "what": "said", "detail": {"text": c["text"]}})
    events.sort(key=lambda e: e["t"])
    out = {"events": events}
    alert = next((e for e in events if e["what"] == "alert_fired"), None)
    diag = next((e for e in events if e["what"] == "diagnosis"), None)
    healed = next((e for e in events if e["what"] == "verify" and e["detail"].get("healthy")), None)
    if alert and diag:
        out["time_to_diagnosis_s"] = round(diag["t"] - alert["t"], 1)
    if alert and healed:
        out["time_to_healthy_s"] = round(healed["t"] - alert["t"], 1)
    if sie is not None:
        out["summary"] = sie.chat_text("Write a 3 sentence incident summary in plain English. Use ONLY the facts given. No times that are not in the facts.",
                                       json.dumps(events, ensure_ascii=False)[:8000])
    (RUNS / f"timeline-{int(time.time())}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out
