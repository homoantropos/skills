// Existing guard helpers. Deliberately NOT re-exported from ./index.ts.

export function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function isNotEmptyArray<T>(value: unknown): value is [T, ...T[]] {
	return Array.isArray(value) && value.length > 0;
}
