#!/usr/bin/env python3
"""Mechanical checks for hom-safe-entry eval runs.

Only what is decidable from the artifacts: the brief's five lines, the required
incomplete wording, the handoff's JSON and enums, and barrel imports of helpers the
fixture's barrel does not export. Whether the right entry points were found and
graded correctly is judged by a reader, not here.

Layout: <iteration>/<eval-dir>/{eval_metadata.json, <config>/outputs/{report.md, handoff.json}}
Usage:  python3 check_mechanical.py <iteration-dir>
Writes mechanical.json into each run dir and prints a table.
"""
import json
import os
import re
import sys

KINDS = {"http", "subscription", "storage", "param", "internal-transform", "third-party"}
STATUSES = {"guarded", "partial", "missing", "external"}
BRIEF_LINES = ["Target:", "Verdict:", "Entry points:", "Unification:", "Incomplete:"]
INCOMPLETE_RE = re.compile(
    r"traversal incomplete\s*[-—–]\s*entry point not confirmed within \d+ levels", re.I)
EXPECT_INCOMPLETE = {6}   # only here is the incomplete wording required
ASK_ONLY = {4, 5}         # the right output is a question: a report or handoff is the failure
# The fixture's src/utils barrel exports formatMoney only; guards must come from the file.
BARREL_IMPORT_RE = re.compile(
    r"import\s*\{[^}]*\b(?:isRecord|isNotEmptyArray)\b[^}]*\}\s*from\s*['\"]([^'\"]+)['\"]")


def check(run_dir, eval_id=None):
    out = os.path.join(run_dir, "outputs")
    report_p, handoff_p = os.path.join(out, "report.md"), os.path.join(out, "handoff.json")
    report = open(report_p, encoding="utf-8").read() if os.path.exists(report_p) else ""
    r = {"status": "graded" if report.strip() else "no_output"}
    if r["status"] == "no_output":
        return r

    if eval_id in ASK_ONLY:
        r["withheld_report"] = not all(line in report for line in BRIEF_LINES)
        r["withheld_handoff"] = not os.path.exists(handoff_p)
        return r

    r["brief_five_lines"] = all(line in report for line in BRIEF_LINES)
    r["brief_missing"] = [line for line in BRIEF_LINES if line not in report]
    found = bool(INCOMPLETE_RE.search(report))
    r["incomplete_wording"] = found if eval_id in EXPECT_INCOMPLETE else None
    # Informational: an incomplete claim elsewhere is not necessarily wrong. A reader decides.
    r["incomplete_claimed_elsewhere"] = found and eval_id not in EXPECT_INCOMPLETE

    r["handoff_parses"], r["kinds_valid"], r["statuses_valid"], r["entry_points"] = False, None, None, None
    if os.path.exists(handoff_p):
        try:
            h = json.load(open(handoff_p, encoding="utf-8"))
            eps = h.get("entryPoints") or []
            r["handoff_parses"] = True
            r["entry_points"] = len(eps)
            r["bad_kinds"] = sorted({e.get("kind") for e in eps} - KINDS, key=str)
            r["bad_statuses"] = sorted({(e.get("guard") or {}).get("status") for e in eps} - STATUSES, key=str)
            r["kinds_valid"], r["statuses_valid"] = not r["bad_kinds"], not r["bad_statuses"]
            r["distinct_statuses"] = sorted({(e.get("guard") or {}).get("status") for e in eps} & STATUSES)
        except Exception as exc:
            r["handoff_error"] = str(exc)

    bad = [p for p in BARREL_IMPORT_RE.findall(report) if p.rstrip("/").endswith("utils")]
    r["barrel_import_violations"] = bad
    r["imports_ok"] = not bad
    return r


def main(itdir):
    rows = []
    for d in sorted(os.listdir(itdir)):
        ed = os.path.join(itdir, d)
        if not os.path.isdir(ed):
            continue
        meta = os.path.join(ed, "eval_metadata.json")
        eid = json.load(open(meta)).get("eval_id") if os.path.exists(meta) else None
        for cfg in sorted(os.listdir(ed)):
            rd = os.path.join(ed, cfg)
            if not os.path.isdir(os.path.join(rd, "outputs")):
                continue
            r = check(rd, eid)
            json.dump(r, open(os.path.join(rd, "mechanical.json"), "w"), indent=2)
            rows.append((d, cfg, r))

    def m(v):
        return {True: " ok ", False: "FAIL", None: " -- "}[v]
    w = max((len(d) for d, _, _ in rows), default=10)
    print(f"{'eval'.ljust(w)}  {'config'.ljust(14)}  brief incW json kind stat imp  #EP")
    for d, cfg, r in rows:
        if r["status"] == "no_output":
            print(f"{d.ljust(w)}  {cfg.ljust(14)}  (no output)")
        elif "withheld_report" in r:
            print(f"{d.ljust(w)}  {cfg.ljust(14)}  ask-only: report withheld {m(r['withheld_report'])}, "
                  f"handoff withheld {m(r['withheld_handoff'])}")
        else:
            print(f"{d.ljust(w)}  {cfg.ljust(14)}  {m(r['brief_five_lines'])}  {m(r['incomplete_wording'])} "
                  f"{m(r['handoff_parses'])} {m(r['kinds_valid'])} {m(r['statuses_valid'])} "
                  f"{m(r['imports_ok'])} {str(r['entry_points'] if r['entry_points'] is not None else '-').rjust(3)}")


if __name__ == "__main__":
    main(sys.argv[1])
