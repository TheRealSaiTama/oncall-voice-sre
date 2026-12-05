"""No-SIE smoke test on the real cluster: for each fault, reset, inject, wait, collect evidence, use the
rules-only guess to build the patch, approve it (scripted 'haan'), apply, verify. Proves the cluster side works.
This is NOT the eval, the eval uses SIE and frozen fault lists (eval/)."""
import json, sys, time
sys.path.insert(0, ".")
from oncall import approvals, chaos, patches
from oncall.kube import apply_patch
from oncall.triage import collect, pick_target, rules_guess
from oncall.verify import verify

faults = sys.argv[1:] or chaos.FAULTS
rows = []
for f in faults:
    chaos.reset()
    inj = chaos.inject(f)
    t0 = time.time()
    from oncall.alerts import wait_for_alert
    alert = wait_for_alert(180)
    dep = pick_target()
    ev = collect(dep)
    g = rules_guess(ev)
    p = patches.propose(dep, g, ev["change"], ev["facts"]) if g else None
    row = {"fault": f, "target": dep, "guess": g, "patch": p.describe() if p else None, "detect_s": round(time.time() - t0, 1)}
    if p:
        prop = approvals.propose(p)
        tok = approvals.approve_by_voice(prop, "haan apply kar do", who="smoke-test")["token"]
        row["applied"] = apply_patch(p, tok)["ok"]
        v = verify(dep if f != "dependency_down" else "orders")
        row["healthy"] = v["healthy"]; row["checks"] = v["checks"]
    print(json.dumps(row), flush=True)
    rows.append(row)
chaos.reset()
print("SUMMARY", sum(r.get("healthy", False) for r in rows), "of", len(rows), "healed and verified")
