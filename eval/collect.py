"""Step 1 of the eval (real cluster): for each fault, reset, inject, wait for the alert, save the evidence ONCE
(structured evidence for the agent + raw kubectl dumps for the plain-LLM baseline). Every mode is later scored on
the same frozen snapshots, so the comparison is fair and repeatable. About 1.5 min per fault."""
import json, sys, time
sys.path.insert(0, ".")
from oncall import chaos
from oncall.alerts import wait_for_alert
from oncall.config import ns
from oncall.kube import kubectl
from oncall.triage import collect, pick_target

rows = json.load(open("eval/faults.json"))
only = set(sys.argv[1:])
for r in rows:
    if only and r["split"] not in only and r["id"] not in only:
        continue
    chaos.reset()
    chaos.inject(r["fault"], r.get("service", "orders"), r.get("param"))
    alert = wait_for_alert(180)
    dep = pick_target()
    ev = collect(dep) if dep else None
    raw = {}
    for name, args in {"pods": ["get", "pods", "-o", "wide"], "deploy": ["describe", "deploy"], "describe_pods": ["describe", "pods"],
                       "events": ["get", "events", "--sort-by=.lastTimestamp"]}.items():
        raw[name] = kubectl(["-n", ns(), *args])[1][-12000:]
    snap = {"spec": r, "alert": alert, "target": dep, "evidence": ev, "raw": raw, "t": time.time()}
    json.dump(snap, open(f"eval/snapshots/{r['id']}.json", "w"), default=str, indent=1)
    print(r["id"], "alert" if alert else "NO ALERT", dep, flush=True)
chaos.reset()
