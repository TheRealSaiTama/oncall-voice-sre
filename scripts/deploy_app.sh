#!/usr/bin/env bash
# (Re)deploys the demo shop to a clean, healthy state. Safe to run any time.
set -euo pipefail
cd "$(dirname "$0")/.."
kubectl apply -f k8s/app.yaml >/dev/null   # creates the namespace first
kubectl -n shop create configmap orders-code --from-file=orders_app.py=k8s/orders_app.py --dry-run=client -o yaml | kubectl apply -f - >/dev/null
kubectl apply -f k8s/app.yaml
kubectl -n shop rollout status deploy/redis --timeout=180s
kubectl -n shop rollout status deploy/orders --timeout=180s
kubectl -n shop rollout status deploy/web --timeout=180s
.venv/bin/python -c "from oncall.kube import snapshot_last_good; snapshot_last_good()" && echo "last good snapshot saved"
