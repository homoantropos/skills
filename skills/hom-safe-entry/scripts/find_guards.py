#!/usr/bin/env python3
"""List the guard helpers a JS/TS project already has, so suggested guards reuse them.

Finds exported type predicates (`value is T`) and exported functions named
is*/has*/assert*/ensure*, says whether a sibling index barrel re-exports each file,
and lists schema libraries already in package.json (to credit, never to propose).

Usage: python3 find_guards.py [project-root]   (default: cwd)
Prints plain text: one helper per line. Reads files only; never writes.
"""
import json
import os
import re
import sys

EXTS = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs")
SKIP_DIRS = {"node_modules", ".git", "dist", "build", "coverage", ".next", ".nuxt",
             ".angular", ".svelte-kit", "out", "vendor", ".hom", "android", "ios"}
SPEC_RE = re.compile(r"\.(spec|test|stories)\.[cm]?[jt]sx?$|\.d\.ts$")
MAX_HELPERS = 60

FUNC_RE = re.compile(
    r"^export\s+(?:async\s+)?function\s+(\w+)\s*(<[^(]*>)?\s*\(([^)]*)\)\s*(?::\s*([^{]+?))?\s*\{", re.M)
ARROW_RE = re.compile(
    r"^export\s+const\s+(\w+)\s*=\s*(?:<[^(]*>)?\s*\(([^)]*)\)\s*(?::\s*([^=]+?))?\s*=>", re.M)
NAME_RE = re.compile(r"^(is|has|assert|ensure)[A-Z_]")
SCHEMA_LIBS = ["zod", "valibot", "yup", "io-ts", "superstruct", "class-validator", "ajv",
               "@sinclair/typebox", "arktype", "joi", "@effect/schema", "effect"]


def walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in filenames:
            if name.endswith(EXTS) and not SPEC_RE.search(name):
                yield os.path.join(dirpath, name)


def barrel_status(path):
    """'yes' if a sibling index.* re-exports this module, 'no' if an index exists but
    does not, 'none' if there is no sibling index."""
    folder, base = os.path.split(path)
    stem = re.sub(r"\.[cm]?[jt]sx?$", "", base)
    if stem == "index":
        return "is-barrel"
    for ext in EXTS:
        idx = os.path.join(folder, "index" + ext)
        if os.path.exists(idx):
            text = open(idx, encoding="utf-8", errors="ignore").read()
            text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)  # comments don't export
            return "yes" if re.search(rf"from\s+['\"]\./{re.escape(stem)}(\.[cm]?[jt]sx?)?['\"]", text) else "no"
    return "none"


def main(root):
    root = os.path.abspath(root)
    helpers = []
    for path in walk(root):
        try:
            text = open(path, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        found = []
        for m in FUNC_RE.finditer(text):
            found.append((m.group(1), m.group(3), m.group(4), m.start()))
        for m in ARROW_RE.finditer(text):
            found.append((m.group(1), m.group(2), m.group(3), m.start()))
        for name, params, ret, pos in found:
            ret = ret or "(no return type)"
            predicate = " is " in f" {ret} "
            if not (predicate or NAME_RE.match(name)):
                continue
            line = text.count("\n", 0, pos) + 1
            rel = os.path.relpath(path, root)
            helpers.append((rel, line, name, " ".join(params.split()), " ".join(ret.split()),
                            barrel_status(path)))

    pkg = {}
    try:
        pkg = json.load(open(os.path.join(root, "package.json"), encoding="utf-8"))
    except Exception:
        pass
    deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
    schema = [lib for lib in SCHEMA_LIBS if lib in deps]

    print(f"guard helpers: {len(helpers)}" + (f" (first {MAX_HELPERS} shown)" if len(helpers) > MAX_HELPERS else ""))
    for rel, line, name, params, ret, barrel in sorted(helpers)[:MAX_HELPERS]:
        print(f"{rel}:{line}  {name}({params}): {ret}  [barrel: {barrel}]")
    print("schema libraries in package.json: " + (", ".join(schema) if schema else "none"))
    print("barrel: yes = import from the folder works; no/none = import the file itself.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.getcwd()))
