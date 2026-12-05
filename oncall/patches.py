"""Turn a diagnosis into ONE typed patch. Preference: revert exactly the field that changed in the newest
revision (smallest blast radius), else a bounded fallback. No patch -> the agent says it is unsure."""
from __future__ import annotations

import re
from .kube import Patch, secret_keys
from .config import policy


def _diff_key(diff: dict, pattern: str):
    for k, v in diff.items():
        m = re.search(pattern, k)
        if m:
            return k, v, m
    return None, None, None


def propose(dep: str, failure_type: str, change: dict, facts: dict) -> Patch | None:
    diff = change.get("template_diff", {})
    if failure_type == "bad_image":
        k, v, m = _diff_key(diff, r"^containers\[([^\]]+)\]\.image$")
        if k and v["from"]:
            return Patch("set_image", dep, {"container": m.group(1), "image": v["from"]},
                         why=f"newest revision changed image {v['from']} -> {v['to']}, setting it back")
        if change.get("previous_revision"):
            return Patch("rollout_undo", dep, {"revision": change["previous_revision"]}, why="image cannot be pulled, roll back")
    if failure_type == "bad_probe":
        k, v, m = _diff_key(diff, r"^containers\[[^\]]+\]\.(readinessProbe|livenessProbe)\.httpGet\.path$")
        if k and v["from"]:
            return Patch("set_probe", dep, {"probe": m.group(1), "path": v["from"]},
                         why=f"{m.group(1)} path changed {v['from']} -> {v['to']}, the app serves {v['from']}")
    if failure_type == "missing_secret":
        k, v, m = _diff_key(diff, r"^containers\[[^\]]+\]\.env\[([^\]]+)\]\.valueFrom\.secretKeyRef\.(name|key)$")
        if k:
            env = m.group(1)
            base = k.rsplit(".", 1)[0]
            name_k, key_k = base + ".name", base + ".key"
            secret = diff.get(name_k, {}).get("from") or facts.get("secret_refs", {}).get(env, {}).get("name")
            key = diff.get(key_k, {}).get("from") or facts.get("secret_refs", {}).get(env, {}).get("key")
            if secret in secret_keys() and key in secret_keys()[secret]:
                return Patch("set_secret_ref", dep, {"env": env, "secret": secret, "key": key},
                             why=f"{env} points at a secret that does not exist; {secret}/{key} exists and was used before")
    if failure_type == "oomkilled":
        k, v, m = _diff_key(diff, r"^containers\[[^\]]+\]\.env\[([^\]]+)\]\.value$")
        if k and v["from"] is not None:
            return Patch("set_env", dep, {"name": m.group(1), "value": v["from"]},
                         why=f"memory went up after {m.group(1)} changed {v['from']} -> {v['to']}, reverting that change")
        lim = facts.get("memory_limit_mi")
        if lim:
            new = min(lim * 2, policy()["actions"]["max_memory_limit_mi"])
            if new > lim:
                return Patch("set_memory_limit", dep, {"limit": f"{new}Mi"}, why=f"no recent change found, raising limit {lim}Mi -> {new}Mi")
    if failure_type == "crashloop_config":
        drift = change.get("config_drift", {})
        if drift:
            key, v = next(iter(drift.items()))
            cm, k = key.split("/", 1)
            return Patch("restore_config_key", dep, {"configmap": cm, "key": k, "value": v["from"]},
                         why=f"{cm}/{k} differs from the last good snapshot")
    if failure_type == "dependency_down":
        for d, v in change.get("replica_drift", {}).items():
            if v["to"] == 0 and v["from"]:
                return Patch("scale_up", d, {"replicas": v["from"]}, why=f"{d} is at 0 replicas, normal is {v['from']}")
    return None
