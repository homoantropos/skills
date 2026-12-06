/**
 * Renders a Jest run of hom-break-test's guard specs into a GitHub step summary.
 * Optional: see ../references/ci.md. Jest only (it reads `jest --json` output).
 *
 * The guard step is `continue-on-error: true`, so the job goes green whatever happens here. That
 * makes the log the only place a finding could live, and nobody expands a log inside a passing job —
 * so the finding has to surface on the run page itself. That is all this script does.
 *
 * Usage: node guard_summary.cjs <jest --json --outputFile path>  (copy it into your repo first)
 */

const fs = require('fs');

const MAX_ROWS = 20;

const resultsPath = process.argv[2];

function out(markdown) {
	process.stdout.write(`${markdown}\n`);
}

function escapeCell(text) {
	return String(text).replace(/\|/g, '\\|').replace(/\r?\n/g, ' ').trim();
}

/** Jest reports a load failure in `message` (ANSI-coloured) with no assertions attached. */
function firstErrorLine(suite) {
	const raw = suite.message || '';
	const lines = raw
		// eslint-disable-next-line no-control-regex
		.replace(/\u001b\[[0-9;]*m/g, '')
		.split('\n')
		.map((line) => line.trim())
		.filter(Boolean)
		.filter((line) => !/^●\s*Test suite failed to run$/.test(line));
	return (lines[0] || 'suite failed to load').slice(0, 160);
}

/** Entry point ids live in the describe titles the generated specs use ("EP-2 · storage"). */
function entryPointOf(assertion) {
	const titles = [...(assertion.ancestorTitles || []), assertion.title || ''];
	const match = titles.join(' ').match(/EP-\d+/);
	return match ? match[0] : '—';
}

function table(header, rows) {
	out(`| ${header.join(' | ')} |`);
	out(`|${header.map(() => '---').join('|')}|`);
	for (const row of rows.slice(0, MAX_ROWS)) {
		out(`| ${row.map(escapeCell).join(' | ')} |`);
	}
	if (rows.length > MAX_ROWS) {
		const overflow = ['…', `_${rows.length - MAX_ROWS} more not listed — see the step log_`];
		while (overflow.length < header.length) overflow.push('');
		out(`| ${overflow.slice(0, header.length).join(' | ')} |`);
	}
	out('');
}

out('## Guard fuzz tests');
out('');

if (!resultsPath || !fs.existsSync(resultsPath)) {
	out('The run produced no results file — jest failed to start, or `test:guards` is not defined on');
	out('this branch. This is a runner problem, not a guard verdict. See the step log.');
	process.exit(0);
}

let report;
try {
	report = JSON.parse(fs.readFileSync(resultsPath, 'utf8'));
} catch (error) {
	out(`Could not parse the jest results file: \`${error.message}\`. See the step log.`);
	process.exit(0);
}

// A suite that throws on load reports zero tests, so `numTotalTests` alone cannot tell "no specs
// exist" from "every spec failed to load". Only the absence of suites means the former; anything
// else falls through to the broken-spec table below, which is the whole point of having one.
if (!report.numTotalTests && !(report.testResults || []).length) {
	out('No `*.guard-fuzz.spec.ts` in the repo yet — nothing to fuzz.');
	out('');
	out('Generate one with hom-safe-entry on a method, then hom-break-test.');
	process.exit(0);
}

const expectedRed = [];
const regressions = [];
const brokenSpecs = [];

for (const suite of report.testResults || []) {
	const spec = (suite.name || '').replace(`${process.cwd()}/`, '');

	// Per the skill, a runner error and a guard failure mean opposite things and must never be
	// reported as one number. Jest's --json suite object carries no explicit flag for this:
	// `formatTestResult` emits only {assertionResults, coverage, endTime, message, name, startTime,
	// status, summary}, and a suite that threw on load arrives as failed-with-zero-assertions, its
	// reason in `message`. So this shape IS the signal — there is nothing more explicit to test.
	// Cross-check the count against report.numRuntimeErrorTestSuites if this ever looks wrong.
	if (!suite.assertionResults?.length && suite.status === 'failed') {
		brokenSpecs.push([spec, firstErrorLine(suite)]);
		continue;
	}

	for (const assertion of suite.assertionResults || []) {
		if (assertion.status !== 'failed') continue;
		const row = [entryPointOf(assertion), assertion.title, spec];
		if (/EXPECTED[- ]RED/i.test(assertion.title)) {
			expectedRed.push(row);
		} else {
			regressions.push(row);
		}
	}
}

const passed = report.numPassedTests || 0;
const failed = report.numFailedTests || 0;
const suites = (report.testResults || []).length;

const broken = brokenSpecs.length ? ` · ${brokenSpecs.length} failed to load` : '';
out(
	`**${passed} passed · ${failed} failed${broken}** across ${suites} spec file` +
		`${suites === 1 ? '' : 's'}. This step is non-blocking and does not gate the build.`,
);
out('');

if (regressions.length) {
	out(`### ❌ Regressions — ${regressions.length} guard(s) that should have held did not`);
	out('');
	table(['Entry point', 'Malformed input rejected?', 'Spec'], regressions);
}

if (expectedRed.length) {
	out(`### ⚠️ Expected-red — ${expectedRed.length} boundary(s) with no guard yet`);
	out('');
	out('These are known gaps, not flakiness: the suggested guard is in the hom-safe-entry report and');
	out('each test goes green when it lands.');
	out('');
	table(['Entry point', 'Test', 'Spec'], expectedRed);
}

if (brokenSpecs.length) {
	out(`### 💥 ${brokenSpecs.length} spec(s) failed to run — not a guard verdict`);
	out('');
	out('A transform error, DI failure or missing mock means the test is broken, not the guard.');
	out('');
	table(['Spec', 'Error'], brokenSpecs);
}

if (!failed && !brokenSpecs.length) {
	out('Every fuzzed boundary held. ✅');
}
