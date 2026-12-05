#!/usr/bin/env bash
# Loads the 3 demo images into the kind node. Needed where the kind node cannot reach Docker Hub
# (true on the build box). On a normal laptop the node pulls by itself and this is optional.
set -euo pipefail
for i in python:3.12-slim redis:7-alpine nginx:1.27-alpine; do
  docker pull -q "$i" >/dev/null
  f="/tmp/$(echo "$i" | tr ':/' '__').tar"
  docker save --platform linux/amd64 "$i" -o "$f"
  docker exec -i oncall-control-plane ctr -n k8s.io images import - < "$f" >/dev/null
  echo "loaded $i"
done
