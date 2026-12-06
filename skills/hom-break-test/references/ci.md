# Optional: a separate, non-blocking CI step for guard specs

Without this, expected-red tests use the runner's expected-failure marker and live in the default suite (see `runner.md`). That works, but a known gap stays quiet. If the team wants gaps **loud but not blocking** — a red test that never stops a build — set up a carve-out. This is a recipe for the **user**: hom-break-test never edits project config or CI, and never runs `test:guards` or any other npm script itself.

## Jest

`jest.config.ts` — keep generated specs out of the default run:

```ts
testPathIgnorePatterns: ['/node_modules/', '\\.guard-fuzz\\.spec\\.ts$'],
```

`package.json` — their own script:

```json
"test:guards": "jest --passWithNoTests --testPathIgnorePatterns \"/node_modules/\" --testMatch \"**/*.guard-fuzz.spec.ts\""
```

`--passWithNoTests` keeps the step green until a guard spec exists, so a red there is always a finding.

## Vitest

`vitest.config.ts` — `exclude: [...configDefaults.exclude, '**/*.guard-fuzz.spec.ts']` (import `configDefaults` from `vitest/config`).

`vitest.guards.config.ts` — merges the main config and includes only guard specs:

```ts
import { defineConfig, mergeConfig } from 'vitest/config';
import base from './vitest.config';

export default mergeConfig(base, defineConfig({
	test: { include: ['**/*.guard-fuzz.spec.ts'], exclude: ['**/node_modules/**'], passWithNoTests: true },
}));
```

`package.json`: `"test:guards": "vitest run --config vitest.guards.config.ts"`.

## Lint

If a blocking lint step runs on specs, either keep generated specs lint-clean (preferred) or add `**/*.guard-fuzz.spec.ts` to the linter's ignores — then nothing will flag a stray import in them.

## GitHub Actions (Jest)

A green job hides its log, so write the result to the run page. Copy `scripts/guard_summary.cjs` from this skill into the repo (e.g. `tools/guard_summary.cjs`), then:

```yaml
- name: Guard fuzz tests (non-blocking)
  continue-on-error: true
  run: |
    RESULTS="${RUNNER_TEMP:-.}/guard-results.json"
    status=0
    npm run --if-present test:guards -- --json --outputFile="$RESULTS" || status=$?
    node tools/guard_summary.cjs "$RESULTS" >> "$GITHUB_STEP_SUMMARY"
    exit $status
```

The summary keeps three things apart that must never be pooled: **regressions** (a guard that should hold didn't), **expected-red** (no guard yet), and **specs that failed to run** (a broken test, not a verdict). It reads the `EP-N` id from each `describe` title — which is why every generated `describe` starts with one.
