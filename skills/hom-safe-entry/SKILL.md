---
name: hom-safe-entry
description: "Traces where one JS/TS method's input enters the app (HTTP, storage, params, events, plugins) and grades the runtime guard at each entry. Use for \"check guards for X\", \"is this input validated\"."
---

# hom-safe-entry

A crash on `undefined.length` invites a check where it crashed — the deepest point, one symptom. This skill finds where the data **entered the app** from outside your control: a guard there protects every consumer at once. Two rules follow:

- **A guard at the wrong depth is worse than none** — it looks handled. If the trace can't reach a real origin, say "not reached", never "guard it here".
- **Scattered guards are a smell.** Five `resp?.data || []` invite a forgotten sixth; say so.

JS/TS only. Writes no guard code, runs no tests, never stages or commits. Report in the language of the user's request; JSON keys and enums stay English.

## Safety

- Writes only `<project>/.hom/guards/<handoff>.json`. Creates, changes or deletes nothing else.
- Never open or search `.env*`, key or certificate files, or credential stores (exclude them from every grep). Record an env var by name, never its value.
- No secret in the report or handoff: write `[REDACTED: <kind>]`. After writing the handoff, run `python3 <dir>/scripts/redact_secrets.py <handoff>`.

## Run cold

The session that wrote the method answers from memory, and tracing reads many throwaway files. If you can start a subagent, give it: *"Read `<dir>/SKILL.md` and follow it to trace `<target>` in `<project>`. Don't read this session's history. Return the report and the handoff path."* (`<dir>` = folder of this SKILL.md). Relay its report verbatim. No subagents → run inline and say the read was not cold. Subagent: don't delegate.

## Steps

0. **Lock one target or ask.** `Class.method`, `file:method`, or a bare name matching once (say which file). Several matches → list them with files and ask. No method ("check the order service") → ask. Never pick one or scan: a wrong target gives a confident, irrelevant report.
1. **Name the inputs:** each parameter; fields read off `this` that the method doesn't set; data it fetches itself (service call, storage read, route read) — followed *down*. Values computed from these aren't separate inputs.
2. **Walk up** each parameter's call sites, ≤ 3 levels. Values may come from a template binding, a component prop/`@Input`, a resolver or modal payload. No callers in the project → the framework or a public API calls it: classify the parameter by what it is (`URLSearchParams` → `param`, a request → `http`); that's a stop, not "incomplete".
3. **Walk down** what the method fetches, ≤ 3 levels, to the real boundary (component → service → `fetch`/storage). Record the origin at that last hop.
4. **Types: one level.** Open the declared type and list its fields; don't expand nested types. Flag `any` or untyped values: the strongest sign of a missing guard.

## Stop at

| Stop | `kind` |
|---|---|
| Incoming data over the network: response, socket message, server request body | `http` |
| Event bus, emitter, `Subject` fed from outside, `postMessage` | `subscription` |
| Storage read: localStorage, IndexedDB, cookies, file, DB row, cache | `storage` |
| Route/query param, URL, CLI arg, env var | `param` |
| Own code that **changes the shape** (adapter, reshaping `map`) — guard after it | `internal-transform` |
| Code you can't read into (native plugin, SDK, `node_modules`) — always unguarded | `third-party` |
| Literal, constant, enum — nothing to guard, record and move on | dead end |

A pass-through (rename, same-shape spread or `map`) is not a stop — keep walking. Signatures per stack: `references/boundaries.md`; read it during the trace.

**Depth cap.** A branch that hits 3 levels with no stop is *not* an entry point. Report it as **traversal incomplete — entry point not confirmed within 3 levels** (`<direction>` from `<file>:<line>`, stopped at `<file>:<line>`) and name the method to re-run this skill on. Chain bounded traces to go deeper; never silently extend the cap. Incomplete is a normal result.

## Grade each entry point

Ask: **between origin and use, does anything check this at runtime?**

- Counts: presence check, non-empty array/object/string, `Number.isFinite`/range, `Array.isArray`, `instanceof`, early return/throw, a schema parse the project already uses.
- Defaults (`|| []`, `?? {}`) guard **absence, not type**: `{}` or `"x"` passes. Default only → `partial`.
- Doesn't count: optional chaining alone (moves the failure down), TS types and generics (erased), `try/catch`, a `console.warn` without a branch.

Grades: `guarded`, `partial` (not every path, or the wrong level: array checked, elements read unchecked), `missing`, `external` (`third-party`). `guarded` is a hypothesis until **hom-break-test** fuzzes it.

For anything not `guarded`, suggest the guard: where it goes and the code. First list the project's existing helpers:

```sh
python3 <dir>/scripts/find_guards.py <project-root>
```

Reuse them with a real import path (check the barrel before importing from it); match the file's style. Scope is "safe to touch", not schema conformance: never suggest adding zod or per-field validators. Calibration and placement: `references/grading.md` — read before writing guard code.

**Unification:** two or more entry points feeding one shape → `not-needed`, `trivial` or `refactor`, defined in `references/handoff.md`.

## Output

**Part A — brief**, five lines, no preamble:

```
**Target:** OrderPage.open (src/ui/order-page.ts:17)
**Verdict:** UNGUARDED — 2 of 3 entry points have no full runtime check
**Entry points:** 3 (3 param) + 0 dead ends
**Unification:** not-needed — three different params
**Incomplete:** none
```

Keep `**Incomplete:** none`.

**Part B — detail**, one block per entry point, `missing` → `external` → `partial` → `guarded`; then incomplete traversals; then unification.

**Part C — handoff** for hom-break-test: `<project>/.hom/guards/safe-entry-<Class>.<method>.json` (create the folder); print the path last. Block template and JSON schema: `references/handoff.md` — read before writing either; keep the enums exact.
