# Grading and suggested guards

## Calibration — the calls that trip people up

- `JSON.parse(raw) || []`, `(await get(key)) ?? []` — **`partial`, not `guarded`.** The default fires for falsy values only, so `{}`, `"x"`, `5`, `true` pass unchanged. It does cover the missing-key case (and the failed-parse case when the wrapper returns `null` on error), which is why it isn't `missing` either. Credit the absence check, then ask separately what establishes the type. This idiom is everywhere and is the easiest way to record a false `guarded`.
- `JSON.parse` itself **throws** on corrupt input. A read with no `try` around the parse and no fallback is unguarded against corruption even when it has a default.
- `if (body.status)` before `body.data.items.map(...)` — **not a guard.** The condition dereferences `body` unchecked, and it says nothing about `data.items`. Grade by the deepest field the target actually reads.
- `if (id)` on `Number(param)` — **`partial`.** It stops `NaN`, `0` and absence, but `-1`, `1.5` and `Infinity` are truthy and get through.
- `resp?.data?.map(...)` — **not a guard.** It yields `undefined` and moves the failure a line down.
- `get<T>()`, `as Order[]`, typed HTTP clients, codegen types — **not a guard.** The compiler trusts it; nobody checked it at runtime.
- A schema parse the project already runs at the boundary (`Order.parse(body)`, a NestJS `ValidationPipe`, a response validator option) — **is a guard.** Read what it covers; a schema with `.passthrough()` or `any` fields is `partial` for those fields.

## Suggesting guard code

1. **Reuse before inventing.** Run `scripts/find_guards.py <project-root>` and use what it lists. A new `isValidArray` beside an existing `isNotEmptyArray` is exactly the scattered-guard problem this skill reports.
2. **Real import paths.** The script prints each helper's file. Before importing from a barrel (`index.ts`), check that the barrel actually re-exports it — a suggestion that doesn't compile costs more trust than no snippet.
3. **Match the file's style:** indentation, blank lines, quotes, naming. A snippet that reads as foreign gets rejected on sight.
4. `unknown` over `any` in new code. If the boundary made a value `any`, narrowing it to `unknown` at the guard is part of the fix — say so.
5. Type predicates (`value is T`) over `boolean` when the caller then uses the value: the guard buys narrowing as well as safety.
6. **No helper for numbers?** Inline `if (!Number.isFinite(id) || id <= 0) return;`. Propose a shared `isValidId` only when the trace found the same check at three or more sites.

## Where a shared guard belongs

- **Generic shape checks** (non-empty, valid number, id) → extend the file where the existing helpers live; don't create a new one.
- **Domain checks** (`isUsableDraft`) → next to the domain model or service they belong to.
- **Don't call the folder `guards/` if the framework already uses that word** (Angular and NestJS route guards, Vue Router navigation guards). A second meaning for one word in the same tree confuses every future reader.

## Out of scope

Full structural or schema validation. Don't suggest adding zod, io-ts, valibot or hand-written per-field validators: this skill asks "is this safe to touch", not "does this match the contract". If the project already validates with a schema library, crediting it is in scope; proposing one is not.
