#!/usr/bin/env python3
"""Decide whether a generated guard spec needs regenerating.

Rewriting the spec on every invocation fills diffs with noise and trains people to
stop reading it. So the spec carries a fingerprint of the hom-safe-entry contract it was
built from, and this script compares that against the contract now.

The fingerprint covers only the fields that change what must be TESTED --
id, kind, origin file/line, declared and consumed shape, guard status, and the
suggested guard code. Prose ("why it matters") is deliberately excluded so rewording
a report does not churn the spec.

Usage: python3 contract_fingerprint.py <handoff.json> [existing-spec.ts]
Prints JSON: current fingerprint, embedded fingerprint, decision, and what moved.
"""
import hashlib
import json
import os
import re
import sys

HEADER_RE = re.compile(r"^//\s*safe-entry-contract:\s*([0-9a-f]{12,64})\s*$", re.M)

# Fields that change what has to be tested. Order is fixed so the hash is stable.
MATERIAL = ["id", "kind", "originFile", "originLine", "declared", "consumedAs",
            "status", "guardCode"]


def material_view(ep):
    """Reduce one entry point to just the fields the tests depend on."""
    origin = ep.get("origin") or {}
    shape = ep.get("shape") or {}
    guard = ep.get("guard") or {}
    suggested = ep.get("suggestedGuard") or {}
    return {
        "id": ep.get("id"),
        "kind": ep.get("kind"),
        "originFile": origin.get("file"),
        "originLine": origin.get("line"),
        "declared": shape.get("declared"),
        "consumedAs": shape.get("consumedAs"),
        "status": guard.get("status"),
        # Normalise whitespace: reindenting a snippet is not a contract change.
        "guardCode": " ".join((suggested.get("code") or "").split()),
    }


def fingerprint(entry_points):
    canon = [ {k: v[k] for k in MATERIAL} for v in
              sorted((material_view(e) for e in entry_points),
                     key=lambda d: str(d["id"])) ]
    blob = json.dumps(canon, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def diff_entry_points(old, new):
    """Human-readable account of what actually moved, for the report line."""
    o = {v["id"]: v for v in (material_view(e) for e in old)}
    n = {v["id"]: v for v in (material_view(e) for e in new)}
    changes = []
    for eid in sorted(set(o) | set(n), key=str):
        if eid not in o:
            changes.append(f"{eid} added ({n[eid]['kind']}/{n[eid]['status']})")
        elif eid not in n:
            changes.append(f"{eid} removed")
        else:
            for k in MATERIAL:
                if o[eid][k] != n[eid][k]:
                    a, b = o[eid][k], n[eid][k]
                    if k == "guardCode":
                        changes.append(f"{eid} suggested guard code changed")
                    else:
                        changes.append(f"{eid} {k} {a} -> {b}")
    return changes


def main(argv):
    if len(argv) < 2:
        print("usage: contract_fingerprint.py <handoff.json> [existing-spec.ts]",
              file=sys.stderr)
        return 2

    handoff_path = argv[1]
    try:
        handoff = json.load(open(handoff_path, encoding="utf-8"))
    except Exception as exc:
        print(json.dumps({"error": f"could not read handoff: {exc}"}, indent=2))
        return 1

    eps = handoff.get("entryPoints")
    if not isinstance(eps, list) or not eps:
        print(json.dumps({
            "error": "handoff has no usable entryPoints[] -- rerun hom-safe-entry",
            "decision": "blocked"}, indent=2))
        return 1

    current = fingerprint(eps)
    spec_path = argv[2] if len(argv) > 2 else None
    embedded = None
    prior = None

    if spec_path and os.path.exists(spec_path):
        text = open(spec_path, encoding="utf-8").read()
        m = HEADER_RE.search(text)
        embedded = m.group(1) if m else None
        sidecar = spec_path + ".contract.json"
        if os.path.exists(sidecar):
            try:
                prior = json.load(open(sidecar, encoding="utf-8")).get("entryPoints")
            except Exception:
                prior = None

    if not spec_path or not os.path.exists(spec_path):
        decision, reason = "generate", "no spec file exists yet"
    elif embedded is None:
        # Never overwrite a file this skill did not generate: it may hold someone's own tests.
        decision, reason = ("blocked",
                            "a file with this name exists but has no safe-entry-contract header -- "
                            "it is not ours. Do not overwrite it; ask the user")
    elif embedded == current:
        decision, reason = "skip", "contract unchanged -- re-run the existing spec, do not rewrite it"
    else:
        decision, reason = "regenerate", "contract changed"

    out = {
        "handoff": handoff_path,
        "specPath": spec_path,
        "currentFingerprint": current,
        "embeddedFingerprint": embedded,
        "decision": decision,
        "reason": reason,
        "entryPointCount": len(eps),
        "summary": [f"{v['id']} {v['kind']}/{v['status']}"
                    for v in sorted((material_view(e) for e in eps), key=lambda d: str(d["id"]))],
    }
    if decision == "regenerate" and prior:
        out["changed"] = diff_entry_points(prior, eps)
    elif decision == "regenerate" and embedded:
        out["changed"] = ["fingerprint differs; no sidecar contract stored, so the "
                          "per-entry-point diff is unavailable -- write "
                          f"{os.path.basename(spec_path)}.contract.json this time"]
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
