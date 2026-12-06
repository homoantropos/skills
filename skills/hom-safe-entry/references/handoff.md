# Report detail and the JSON handoff

## Part B — one block per entry point

Order: `missing` → `external` → `partial` → `guarded`. For `guarded`, two lines are enough.

````
### EP-1 · http · MISSING
**Origin:** src/api/orders-api.ts:17 — `await res.json()` from `fetch('/api/orders')`
**Path:** orders-api.ts:17 → orders-api.ts:20 (the target reads it here)
**Shape:** `any` → consumed as `OrderDto[]` at `body.data.orders`
**Current guard:** `if (body.status)` — dereferences `body` unchecked and doesn't cover `data.orders`
**Why it matters:** a `null` body throws; a body without `data.orders` throws on `.map`.
**Suggested guard:** in orders-api.ts, right after the parse
```ts
import { isRecord } from '../utils/guards';

const body: unknown = await res.json();

if (!isRecord(body) || !isRecord(body.data) || !Array.isArray(body.data.orders)) {
	return [];
}
```
````

Then each incomplete traversal, in the required wording, with the follow-up target. Then unification: verdict, a short paragraph of reasoning, the proposed function if any.

## Unification verdicts

When two or more entry points feed the same shape into the target, ask whether their guards should be one function:

- `not-needed` — one entry point, or genuinely different shapes. One line, stop.
- `trivial` — the guards would be identical, the helper exists or is a few lines, and each call site can call it without restructuring. Name the function and where it goes.
- `refactor` — right in principle, but the entry points sit in different layers or run at different times. Recommend one shared guard **function**; say plainly that the call sites stay separate. Never propose funnelling different code paths through one chokepoint to tidy the diagram.

## Part C — the handoff file

Path: `<project>/.hom/guards/safe-entry-<Class>.<method>.json` (a plain function: `safe-entry-<function>.json`). hom-break-test reads it, so the fields matter more than the prose. Paths are relative to the project root.

```json
{
  "target": { "class": "OrderPage", "method": "open", "file": "src/ui/order-page.ts", "line": 17 },
  "traceConfig": { "maxCallerDepth": 3, "maxCalleeDepth": 3, "typeDepth": 1 },
  "entryPoints": [
    {
      "id": "EP-1",
      "kind": "param",
      "origin": { "file": "src/ui/order-page.ts", "line": 18, "detail": "Number(params.get('id'))" },
      "path": ["src/ui/order-page.ts:18", "src/ui/order-page.ts:21"],
      "shape": { "declared": "number", "consumedAs": "positive integer id in a URL path", "declaredIn": null, "nullable": false, "isAny": false },
      "guard": { "status": "partial", "existing": ["if (id)"], "gap": "-1, 1.5 and Infinity are truthy and reach the URL" },
      "suggestedGuard": { "helpers": [], "importFrom": null, "location": "src/ui/order-page.ts:20", "code": "if (Number.isInteger(id) && id > 0) {" }
    }
  ],
  "deadEnds": [{ "kind": "literal", "file": "src/ui/draft-panel.ts", "line": 4, "detail": "title constant" }],
  "incompleteTraversals": [
    { "direction": "callers", "from": "src/sync/upload-queue.ts:19", "stoppedAt": "src/sync/offline-sync.ts:10", "levelsWalked": 3, "suggestedFollowUpTarget": "OfflineSync.handleOffline" }
  ],
  "unification": { "verdict": "not-needed", "rationale": "…", "proposal": null }
}
```

Exact enums — hom-break-test switches on them:

- `kind`: `http` · `subscription` · `storage` · `param` · `internal-transform` · `third-party`
- `guard.status`: `guarded` · `partial` · `missing` · `external`
- `unification.verdict`: `not-needed` · `trivial` · `refactor`

`suggestedGuard.importFrom` is one path, so list helpers from different files as separate entry points' helpers or put the full imports in `code`. Never invent a path: copy it from `find_guards.py`'s output.
