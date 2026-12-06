# homoantropos / skills

*Skills for Claude — and other agents — by a dabbler who believes AI should help us be more human.*

A set of agent skills in the open SKILL.md format for turning reviews, code checks and long documents into concise, prioritized reports. Findings are ranked by severity so that the most dangerous issues are addressed first.

## Contents

- [Skills](#skills)
- [Severity levels](#severity-levels)
- [How the skills fit together](#how-the-skills-fit-together)
- [Installation](#installation)
- [Learned cases](#learned-cases)
- [Input guards](#input-guards)
- [Safety](#safety)
- [Language](#language)
- [License](#license)

## Skills

All skills live in flat folders (`skills/<name>/`) so that any agent can discover them. They are grouped below by purpose.

### Output formatting

| Skill | Description |
|---|---|
| [`hom-human-readable`](skills/hom-human-readable/SKILL.md) | Converts any long text (a law, contract, specification, report or discussion thread) into an actionable brief: the bottom line, required actions and deadlines, key figures, details with a source reference for every claim, and a list of open questions. Defines the writing rules used by the other skills. |
| [`hom-output-formatting`](skills/hom-output-formatting/SKILL.md) | Takes the **text** of a review or code check, ranks its findings by [severity level](#severity-levels) and verifies them in a fresh context. Marks its own additions with 🔍, flags doubtful fixes and states explicitly when a fix is uncertain. Does not review code itself. Reference cases for each level are in [`ladder/`](skills/hom-output-formatting/ladder/), extended by [learned cases](#learned-cases). |

Each skill can be used on its own.

**Supporting agent:**

| Agent | Description |
|---|---|
| [`hom-output-checker`](agents/hom-output-checker.md) | Runs `hom-output-formatting` in a clean context without file tools, so the check stays independent of the reasoning that produced the review. Because it cannot read files, pass it the output of `skills/hom-output-formatting/scripts/load_ladder.sh` together with the review. Otherwise it warns that severity was assigned by general principles only. |

### Development

| Skill | Description |
|---|---|
| [`hom-pr-comments-prep`](skills/hom-pr-comments-prep/SKILL.md) | Collects the open review comments of a GitHub pull request, excludes resolved and bot threads, marks outdated ones, masks possible secrets, keeps the diff each comment refers to, and passes the result to `hom-output-checker`. |
| [`hom-learn-from-fix`](skills/hom-learn-from-fix/SKILL.md) | After a bug fix, identifies the root cause and actual impact. If the pattern is not yet covered, adds one generalized case to your local severity ladder, with no private details. |
| [`hom-skill-dryer`](skills/hom-skill-dryer/SKILL.md) | Optimizes a finished skill for token cost: tightens the description, keeps only what every run needs, moves rarely used material to `references/`, then runs the skill's evals and overwrites the skill only if they still pass. |

### Input guards (JS/TS)

| Skill | Description |
|---|---|
| [`hom-safe-entry`](skills/hom-safe-entry/SKILL.md) | For one named method, traces where its input data **enters the app** (HTTP, storage, route/URL/env params, events, third-party plugins), at most 3 levels up and down, and grades the runtime guard at each entry point: `guarded`, `partial`, `missing` or `external`. Suggests the guard where the data enters, reusing the project's own helpers, never at the crash site. Says "not reached" instead of guessing. Read-only; writes a JSON handoff for `hom-break-test`. |
| [`hom-break-test`](skills/hom-break-test/SKILL.md) | With your consent (running a spec executes your code), asked before it writes or runs anything, turns `hom-safe-entry`'s claims into permanent regression specs: feeds each entry point deliberately malformed values (`{}` where an array is expected, `-1` and `Infinity` as ids, stale stored objects) and reports which got through. Detects Jest, Vitest or Karma instead of assuming one, regenerates a spec only when the contract changed, and writes missing-guard tests as expected-red. Never writes the guards themselves. |

See [Input guards](#input-guards) for how the two work together.

### General purpose

Planned. `hom-human-readable` already works with any text.

## Severity levels

Every finding is assigned one of five levels:

| | Level | Meaning |
|---|---|---|
| 🔴 | **Killed** (blocker) | Must not ship: incorrect results, crashes, freezes, security vulnerabilities, irreversible data loss, or code built on a false premise. |
| 🟠 | **Wounded** (must fix before commit) | Missing guards, race conditions, resource leaks, layout shift, violations of documented rules. |
| 🟡 | **Kicked in the pants** (should fix) | Possible failures; invasive or unrelated changes. |
| 🔵 | **Scolded** (minor) | Duplication, dead code, poor git hygiene. |
| 🟢 | **Praised** (positive) | Always included: what was done well, in the same order. |

Severity is determined by **how certain the harm is** and **whether an explicit agreement was broken**. Silent incorrect behavior ranks above crashes, because a crash is visible and an incorrect result may not be.

## How the skills fit together

```mermaid
flowchart LR
    PR[GitHub PR] --> prep[hom-pr-comments-prep]
    Review[Any review or<br/>another skill's results] --> checker
    prep -->|prepared package| checker[hom-output-checker<br/>clean context]
    checker --> report[Prioritized report]
    readable[hom-human-readable<br/>writing rules] -.-> checker
    Any[Any long text] --> readable
    Fix[Bug fixed] --> learn[hom-learn-from-fix]
    learn -->|new learned case| own[(Your ladder<br/>~/.hom or project/.hom)]
    base[(Base ladder<br/>hom-output-formatting/ladder)] -.-> checker
    own -.-> checker
    Method[One method] --> safe[hom-safe-entry]
    safe -->|handoff .hom/guards| fuzz[hom-break-test]
    fuzz --> specs[Guard specs<br/>beside the source]
```

## Installation

### Claude Code: plugin (recommended)

```
/plugin marketplace add homoantropos/skills
/plugin install homoantropos@homoantropos
```

The skills and the agent are installed together and are prefixed with the plugin name, for example `homoantropos:hom-output-checker`.

### Claude Code: install script

`hom-output-checker` is an **agent** located in `agents/`, so copying only `skills/` is not sufficient. The install script copies both:

```bash
git clone https://github.com/homoantropos/skills
cd skills
./install.sh                  # all projects: ~/.claude/skills and ~/.claude/agents
./install.sh ~/code/my-app    # one project:  ~/code/my-app/.claude/...
```

Run the script again to update. It replaces only the `hom-*` skills and the agent and never modifies learned cases. Start a new session after installing.

If the agent is unavailable, `hom-pr-comments-prep` falls back to a general-purpose subagent, then to the main session, and notes in the report that the check did not run in a clean context.

### Claude.ai

Upload each skill as a separate ZIP archive via **Customize → Skills → + → Upload a skill** (code execution must be enabled). Archive the entire skill folder so that `hom-output-formatting` includes its `ladder/` directory.

Supported on Claude.ai: `hom-human-readable`, `hom-output-formatting`, `hom-skill-dryer`. `hom-pr-comments-prep`, `hom-learn-from-fix`, `hom-safe-entry` and `hom-break-test` require git, `gh`, Node or local file access, and are intended for Claude Code. On Claude.ai only the base ladder is used.

### Other agents

The skills use the open SKILL.md format: plain Markdown with a short YAML header. Copy the `skills/` folders to the location your agent reads skills from, or point it to [`AGENTS.md`](AGENTS.md).

## Learned cases

The base cases are in [`skills/hom-output-formatting/ladder/`](skills/hom-output-formatting/ladder/), one file per level. Each user or team extends the ladder locally: after a bug fix, `hom-learn-from-fix` may add one generalized case. Learned cases are never sent to this repository.

**Storage.** On the first learned case, the skill asks where to store it:

| Option | Location | Scope |
|---|---|---|
| Personal | `~/.hom/ladder/` | You, in every project on this machine |
| Team | `<your project>/.hom/ladder/` | Everyone on the project, once the folder is committed to your project's repository |

These folders contain only Markdown files with cases. To switch from personal to team storage, copy `~/.hom/ladder/*.md` to `<your project>/.hom/ladder/` and commit it.

**Merge order.** Before each check, `hom-output-formatting` merges cases in the order base → personal → team. If the same pattern appears at two levels, the higher level takes precedence. Updating the skills does not affect learned cases, because they are stored outside the installed skills.

**Format.** Each case is one line: `- <pattern> → <effect>. <reason for this level>`. Cases must not contain secrets, personal data, project, company or customer names, paths or identifiers. Each level file holds up to 30 cases. When a file is full, the skill proposes merging the two most similar cases and writes only with your consent.

## Input guards

When something crashes on `undefined.length`, the reflex is to add a check where it crashed. That patches one symptom at the deepest point and leaves the door open for the next call site. The two guard skills look for the place where the data **crossed into the app**, because a guard there protects every consumer at once.

1. **`hom-safe-entry Class.method`** traces the method and reports each entry point with its grade and a suggested guard. It needs one specific method: if the name is missing or ambiguous it asks instead of guessing. Its grades are hypotheses.
2. **`hom-break-test`** reads the handoff from `<project>/.hom/guards/` and tests those hypotheses against the real code. A `guarded` grade that lets `-1` through is reported as a contradiction.

**Where files go.** The handoff stays in `<project>/.hom/guards/` because it contains project paths; add it to `.gitignore` if you don't want it in the repository. Specs are written beside the source as `*.guard-fuzz.spec.ts`, with a `.contract.json` sidecar that records what they were generated from. Commit both.

**Expected-red tests.** A boundary with no guard gets a test that fails until someone adds the guard. By default it is marked as an expected failure (`it.failing` in Jest, `it.fails` in Vitest): your suite stays green, and the test flips to red the day the guard lands, which tells you to regenerate. If you prefer known gaps to stay visible without blocking builds, [`references/ci.md`](skills/hom-break-test/references/ci.md) has a recipe for a separate, non-blocking CI step.

**Honest limits.**
- JS/TS only.
- A capable model traces data flow well on its own. These skills add discipline and structure: ask for a target instead of scanning, report the depth limit instead of suggesting a guard at the crash site, and hand off a contract another tool can test.
- The 3-level limit hides deep pipeline bugs by design: chain a second trace from where the first stopped.
- Detecting where our own code changes the data's shape (`internal-transform`) is the weakest spot.
- `hom-safe-entry`'s grades can be wrong. That is why `hom-break-test` fuzzes `guarded` claims too: eval 4 of `hom-break-test` gives it a handoff that wrongly grades `if (id)` as `guarded`, and a passing run shows `-1`, `1.5` and `Infinity` reaching the URL.
- No with-skill vs without-skill benchmark is published yet.

Each skill's evals run against a small made-up app in [`skills/hom-safe-entry/evals/files/fixture-app`](skills/hom-safe-entry/evals/files/fixture-app).

## Safety

- No skill outputs, quotes or stores secrets or personal identifiers (passwords, API keys, tokens, card or ID numbers). They are replaced with `[REDACTED: <kind>]`, and a leaked secret is reported as a 🔴 finding with a recommendation to revoke and rotate it.
- `hom-pr-comments-prep` masks secret-like values with a script before PR text reaches the model.
- Skills operate only within your current project and never modify this repository.
- `hom-safe-entry` and `hom-break-test` follow these rules. They are **instructions to the model, not a sandbox**: the scripts enforce some of them, and the rest depend on the model following the skill.
  - **Writes:** `hom-safe-entry` writes only its handoff in `<project>/.hom/guards/`. `hom-break-test` writes only its own `*.guard-fuzz.spec.ts` files and their sidecars, and never overwrites a file it did not generate (enforced by `contract_fingerprint.py`).
  - **Secrets:** neither skill opens or searches `.env` or key files, and both mask secret-like values in what they write with `redact_secrets.py` (pattern-based, so not exhaustive).
  - **Running specs executes your code.** A spec imports your modules, so their top-level code and your test setup run. `hom-break-test` asks before it writes or runs anything. It uses only the project's own installed runner, never `npx`, so nothing is downloaded. It runs only its own specs, in a scrubbed environment (`env -i`): your environment variables, and any tokens in them, are not passed on. Files in your home folder, such as `~/.npmrc`, are still readable. The specs stub network, storage and native calls. Review a generated spec before committing it, as you would any test.

## Language

Skills respond in the language of the request. For example, a request in Ukrainian receives an answer in Ukrainian, and a request in English about a Ukrainian document receives an answer in English.

## License

[MIT](LICENSE)
