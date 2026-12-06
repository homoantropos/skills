# Report format

Read before writing the report. Report in the language of the user's request; the field labels may stay as below.

## Part A — brief

```
**Target:** OrderPage.open (src/ui/order-page.ts:17)
**Contract:** safe-entry-3f9a1c2b7d4e5f60 — generated
**Verdict:** 2 of 3 entry points FAILED — 5 of 14 malformed inputs got through
**Spec:** src/ui/order-page.guard-fuzz.spec.ts (3 expected-red, style it.fails)
**Run:** node_modules/.bin/vitest run src/ui/order-page.guard-fuzz.spec.ts → 14 passed
```

## Part B — detail

One block per entry point, `failed` → `deferred` → `unreachable` → `held` (one line each for `held`): guard under test, input, expected, actual, downstream site, test name and line.

## Closing

Close with: which tests are expected-red and why; anything `unreachable` and its seam; the full-suite command. If the project has no separate guard-test step, mention `references/ci.md` once.
