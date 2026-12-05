"""Writes eval/faults.json once: 42 fault specs (6 types x 7 variants) with a FROZEN split, 12 dev / 30 test.
Thresholds may be tuned on dev only. Do not edit faults.json after the first test run."""
import json, random
V = {
 "crashloop_config": [{"param": p} for p in ["upi_v2", "UPI", "netbanking", "upi-v2", "card2", "", "wallet"]],
 "oomkilled": [{"param": p} for p in ["160", "192", "256", "300", "400", "220", "180"]],
 "bad_probe": [{"service": s, "param": p} for s, p in [("orders", "readinessProbe:/ready"), ("orders", "readinessProbe:/health"),
               ("orders", "livenessProbe:/live"), ("orders", "livenessProbe:/healthz/"), ("web", "readinessProbe:/health"),
               ("web", "readinessProbe:/ready"), ("orders", "readinessProbe:/readiness")]],
 "bad_image": [{"service": s, "param": p} for s, p in [("orders", "python:3.12-slimm"), ("orders", "python:3.21-slim"), ("web", "nginx:1.27-alpinee"),
               ("web", "ngnix:1.27-alpine"), ("redis", "redis:7-alpline"), ("orders", "pyhton:3.12-slim"), ("web", "nginx:9.99")]],
 "missing_secret": [{"param": p} for p in ["orders-db-v2", "orders-db-prod", "ordersdb", "orders-database", "db-orders", "orders-db2", "orders-secret"]],
 "dependency_down": [{} for _ in range(7)],
}
rng = random.Random(7)
rows = []
for t, vs in V.items():
    idx = list(range(7)); rng.shuffle(idx)
    for k, i in enumerate(idx):
        rows.append({"id": f"{t}-{i}", "fault": t, **vs[i], "split": "dev" if k < 2 else "test"})
json.dump(rows, open("eval/faults.json", "w"), indent=1)
print(len(rows), sum(r["split"] == "test" for r in rows), "test")
