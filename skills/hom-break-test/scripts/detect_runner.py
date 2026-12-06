#!/usr/bin/env python3
"""Detect a JS/TS project's real test runner, and how to run one generated guard spec.

A repo can carry leftover Karma config while running Jest, or an Angular builder that
disagrees with the npm scripts. Guessing produces specs that cannot run, so this reads
the evidence and reports it -- including when the evidence disagrees with itself.

`runGuardSpec` runs with a scrubbed environment (`env -i` keeping only PATH, HOME, TMPDIR, LANG)
and the project's own binary in node_modules/.bin -- never npx, which can download a runner or
pick one from its cache. Not installed -> runGuardSpec is null: run nothing, tell the user.

It also decides how an EXPECTED-RED test (a boundary with no guard yet) is written:
- the project keeps guard specs out of its default run -> a plain test, loud in its own step;
- otherwise -> the runner's expected-failure marker (Jest `it.failing`, Vitest `it.fails`),
  so the default suite stays green until the guard lands and the test flips.

Usage: python3 detect_runner.py [project_root]   (default: cwd)
Prints JSON. Reads files only; never writes. Never prints npm script contents (they can hold tokens).
"""
import json
import os
import re
import sys

GENERATED_SUFFIX = ".guard-fuzz.spec.ts"
SCRUBBED_ENV = ('env -i PATH="$PATH" HOME="$HOME" TMPDIR="${TMPDIR:-/tmp}" '
                'LANG="${LANG:-C.UTF-8}" CI=1 NODE_ENV=test ')

RUNNERS = {
    "jest": {
        "deps": ["jest", "jest-preset-angular", "ts-jest", "@jest/globals", "jest-expo"],
        "configs": ["jest.config.ts", "jest.config.js", "jest.config.mjs", "jest.config.cjs",
                    "jest.config.json"],
        "word": "jest",
    },
    "vitest": {
        "deps": ["vitest"],
        "configs": ["vitest.config.ts", "vitest.config.mts", "vitest.config.js",
                    "vitest.config.mjs", "vite.config.ts", "vite.config.js"],
        "word": "vitest",
    },
    "karma-jasmine": {
        "deps": ["karma", "karma-jasmine", "jasmine-core"],
        "configs": ["karma.conf.js", "karma.conf.cjs", "karma.conf.ts"],
        "word": "karma",
    },
}


def load_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def read(path):
    try:
        return open(path, encoding="utf-8", errors="ignore").read()
    except OSError:
        return ""


def major(version):
    m = re.search(r"(\d+)", version or "")
    return int(m.group(1)) if m else None


def angular_test_builder(root):
    ng = load_json(os.path.join(root, "angular.json"))
    if not ng:
        return None
    for proj in (ng.get("projects") or {}).values():
        target = (proj.get("architect") or proj.get("targets") or {}).get("test")
        if target and target.get("builder"):
            return target["builder"]
    return None


def main(root):
    root = os.path.abspath(root)
    pkg = load_json(os.path.join(root, "package.json"))
    if pkg is None:
        print(json.dumps({"runner": None, "error": "No package.json -- not a JS/TS project root."}, indent=2))
        return 1
    deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
    scripts = pkg.get("scripts") or {}
    script_text = " ".join(scripts.values())
    builder = angular_test_builder(root)
    ng_test_in_scripts = bool(re.search(r"\bng\s+test\b", script_text))

    scores = {}
    for name, spec in RUNNERS.items():
        found_deps = [d for d in spec["deps"] if d in deps]
        found_cfg = [c for c in spec["configs"] if os.path.exists(os.path.join(root, c))]
        if name == "vitest" and found_cfg and found_cfg[0].startswith("vite.") \
                and "test" not in read(os.path.join(root, found_cfg[0])):
            found_cfg = []  # a vite config without a test block says nothing about vitest
        if name == "jest" and isinstance(pkg.get("jest"), dict):
            found_cfg.append("package.json#jest")
        in_script = bool(re.search(rf"\b{spec['word']}\b", script_text))
        # `ng test` runs whatever the Angular builder names.
        via_builder = bool(builder and ng_test_in_scripts and (
            spec["word"] in builder or (name == "vitest" and builder.endswith(":unit-test"))))
        scores[name] = {
            "deps": found_deps, "configs": found_cfg,
            "referenced_in_scripts": in_script or via_builder,
            # A script reference is the strongest signal: it is what CI actually runs.
            "score": len(found_deps) + len(found_cfg) + (3 if in_script or via_builder else 0),
        }

    winner = max(scores, key=lambda k: scores[k]["score"])
    if scores[winner]["score"] == 0:
        print(json.dumps({"runner": None, "error": "No test runner detected.", "evidence": scores}, indent=2))
        return 1

    notes = []
    if builder:
        notes.append(f"angular.json test builder: {builder}")
        if "karma" in builder and winner != "karma-jasmine":
            notes.append(f"CONFLICT: angular.json points at Karma but the scripts run {winner}. "
                         "The npm script is what CI executes -- trust it, and say so.")
    for name, s in scores.items():
        if name != winner and s["configs"] and not s["referenced_in_scripts"]:
            notes.append(f"Stale {name} config ({', '.join(s['configs'])}) that nothing runs -- ignore it.")

    cfgs = scores[winner]["configs"]
    cfg = next((c for c in cfgs if "#" not in c), None)
    cfg_text = read(os.path.join(root, cfg)) if cfg else ""
    if winner == "jest" and isinstance(pkg.get("jest"), dict):
        cfg_text += json.dumps(pkg["jest"])
    guard_script = scripts.get("test:guards")

    # Does the default run exclude generated guard specs (the CI carve-out in references/ci.md)?
    excluded = bool(re.search(r"guard-fuzz", cfg_text)) and bool(
        re.search(r"testPathIgnorePatterns|exclude", cfg_text))
    guards_cfg = next((c for c in ("vitest.guards.config.ts", "vitest.guards.config.mts",
                                    "jest.guards.config.ts", "jest.guards.config.js")
                       if os.path.exists(os.path.join(root, c))), None)

    version = major(deps.get("jest") or deps.get("vitest") or deps.get("karma"))
    if winner == "jest":
        base = f"node_modules/.bin/jest --config {cfg}" if cfg else "node_modules/.bin/jest"
        # --runTestsByPath is not optional: after an array option like --testPathIgnorePatterns,
        # a positional path is swallowed as another pattern and the WHOLE suite runs.
        run_guard = (f"{base} --testPathIgnorePatterns \"/node_modules/\" --runTestsByPath <path>"
                     if excluded else f"{base} --runTestsByPath <path>")
        circus = "jest-jasmine2" not in cfg_text
        if excluded:
            red = "plain"
        elif circus and (version is None or version >= 28):
            red = "it.failing"
        else:
            red = "skip-with-reason"
            notes.append("This Jest has no it.failing (needs Jest >= 28 with the default jest-circus runner).")
    elif winner == "vitest":
        base = f"node_modules/.bin/vitest run --config {cfg}" if cfg else "node_modules/.bin/vitest run"
        if excluded and guards_cfg:
            run_guard = f"node_modules/.bin/vitest run --config {guards_cfg} <path>"
        elif excluded:
            run_guard = None
            notes.append("Guard specs are excluded by the vitest config and there is no vitest.guards.config.*: "
                         "don't run anything -- give the user the command to run them themselves.")
        else:
            run_guard = f"{base} <path>"
        red = "plain" if excluded else "it.fails"
    else:
        if builder and "karma" in builder:
            base = "node_modules/.bin/ng test --watch=false"
            run_guard = f"{base} --include <path>"
        else:
            base = f"node_modules/.bin/karma start {cfg} --single-run" if cfg else "node_modules/.bin/karma start --single-run"
            run_guard = None
            notes.append("Plain Karma cannot run one spec file. Do not run the whole suite: mark the entry points "
                         "unreachable under this runner and give the user the command to run it themselves.")
        red = "plain" if excluded else "skip-with-reason"

    if excluded:
        notes.append("Guard specs are excluded from the default run: a plain single-file command reports "
                     "'0 matches' / 'No test files found'. That means filtered out, NOT 'no tests'. Use runGuardSpec.")

    # Run with a scrubbed environment: the spec executes project code and test setup, which must
    # not see the user's tokens. POSIX shells only (env -i); elsewhere, say so and don't run.
    binary = re.match(r"node_modules/\.bin/\S+", base)
    installed = bool(binary and os.path.exists(os.path.join(root, binary.group(0))))
    if run_guard and not installed:
        run_guard = None
        notes.append(f"The runner is not installed ({binary.group(0) if binary else base}). Run nothing: "
                     "ask the user to install the project's dependencies.")
    if run_guard:
        run_guard = SCRUBBED_ENV + run_guard

    out = {
        "runner": winner,
        "runnerMajorVersion": version,
        "configPath": cfg,
        "command": base,
        "runnerInstalled": installed,
        "guardSpecsExcludedFromDefaultConfig": excluded,
        "runGuardSpec": run_guard,
        "hasGuardScript": bool(guard_script),
        "generatedSpecSuffix": GENERATED_SUFFIX,
        "expectedRedStyle": red,
        "evidence": scores,
        "notes": notes,
    }
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.getcwd()))
