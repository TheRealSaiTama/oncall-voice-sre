#!/usr/bin/env bash
# Creates the kind cluster "oncall" if it is not there. Needs docker, kind, kubectl on PATH.
set -euo pipefail
cd "$(dirname "$0")/.."
kind get clusters | grep -qx oncall || kind create cluster --name oncall --config k8s/kind-config.yaml --wait 180s
kubectl config use-context kind-oncall
