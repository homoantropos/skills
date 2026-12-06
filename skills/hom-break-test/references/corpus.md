# The fuzz corpus

Derive values from each entry point's `shape` and `kind`. A URL param and a persisted array fail in different ways; a fixed list applied everywhere wastes cases on impossible inputs and misses the one that breaks.

Every corpus also needs **one well-formed value as a control**. A guard that rejects everything is as broken as one that rejects nothing; only the control tells them apart.

## Universal

| Value | Catches |
|---|---|
| `undefined` | the absence case most guards cover |
| `null` | what `localStorage.getItem` returns for a missing key, and what `JSON.parse('null')` gives |

## Array expected (`consumedAs: T[]`)

| Value | Catches |
|---|---|
| `{}` | **the `\|\| []` hole**: truthy, so the default never fires, then `for…of` throws "is not iterable" |
| `"x"` | worse than `{}`: a string *is* iterable, so it iterates per character — deferred, not thrown |
| `5`, `true` | truthy non-iterable: same hole, immediate throw |
| `[]` | empty: tells `Array.isArray` apart from a non-empty check; often legitimately fine |
| `[null]`, `[undefined]` | right container, wrong elements: a guard that checks the container but not the level the code reads |
| `[{}]` | elements missing the field the target reads |
| duplicate-key elements | see "silent collapse" |

The `{}` + `"x"` pair is the highest-value case wherever `JSON.parse(raw) || []` appears.

## Object expected

| Value | Catches |
|---|---|
| `[]` | arrays are objects: a record check must exclude them |
| `"x"`, `0`, `true` | primitives where a record is expected |
| `{}` | empty: tells "is an object" apart from "has what we read" |
| object missing a field the target reads | **the stale-data case**: the blob was written by an older version |
| object with extra unknown fields | should be tolerated — a guard that rejects these is too strict |

## Number expected — especially `kind: param`

| Value | Catches |
|---|---|
| `Number(null)` → `0`, `Number(undefined)` → `NaN` | the absent param. `URLSearchParams.get` returns `null`, which becomes **0**, not `NaN` |
| `Number('abc')` → `NaN` | non-numeric param |
| `Number('')` → `0` | empty string becomes a valid-looking zero |
| `-1`, `1.5` | truthy: pass `if (id)`, aren't valid ids |
| `Infinity` | passes `!Number.isNaN`, fails `Number.isFinite` |
| `'NaN'` (string) | the round trip: `NaN` serialised into a URL comes back as the **truthy string** `"NaN"` |

## String expected

| Value | Catches |
|---|---|
| `''` | empty; if used as a Map key, see below |
| `'   '` | whitespace: `!!s` passes, `s.trim()` doesn't |
| `123`, `{}` | wrong type where the compiler said `string` |

## Silent collapse — any string used as a key

When a field keys a `Map`/`Set`/record, two entries sharing a key **merge** and one record disappears with no throw and no log. Feed two elements with `''`, two with the same non-empty key, one with `undefined`. **Assert on the output length**, not only the absence of a throw — a test that only checks for exceptions passes straight through this.

## Stale schema — `kind: storage`

Build one value shaped like a *previous* version of the type: drop a field the code now reads, or give a field the type it used to have (a numeric `id` where the code now expects a string). Persisted data outlives the code that wrote it, and a type annotation actively hides this class of input.

## Third-party — `kind: third-party`

Native plugins and SDKs return different shapes per platform. Feed the shape the *other* platform produces: a missing field, a string where the other returns a number, `{}` for a denied permission. These entry points are `external`, so anything that gets through is `failed`, never `held`.

## Results → verdicts

- **`held`** — early return, default substituted, or a controlled throw: the value never reached the code that would misuse it.
- **`failed`** — uncaught throw, `NaN` in output, a record silently dropped, wrong data written.
- **`deferred`** — no throw at the boundary, but a bad value went on: `undefined` from optional chaining, `NaN` into a URL, an empty key collapsing entries. **Name the downstream site.**

`deferred` is most often miscounted as `held`, because nothing goes red where you're looking. When a case throws nothing, check what the value *became* before calling it a pass.
