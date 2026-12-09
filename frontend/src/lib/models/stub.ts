/**
 * The "stub" exercise type.
 */

import type { ModelDef, ModelParseResult } from './types';

function parse(text: string): ModelParseResult {
	const trimmed = text.trim();
	if (trimmed === '') {
		return { object: null, errors: [] };
	}
	let parsed: unknown;
	try {
		parsed = JSON.parse(trimmed);
	} catch {
		return { object: null, errors: ['Invalid JSON'] };
	}
	if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
		return {
			object: null,
			errors: ['Expected a JSON object like { "value": "…" }']
		};
	}
	const value = (parsed as { value?: unknown }).value;
	if (typeof value !== 'string' || value.length === 0) {
		return { object: null, errors: ['"value" must be a non-empty string'] };
	}
	return { object: { value }, errors: [] };
}

function serialize(obj: Record<string, unknown>): string {
	return JSON.stringify(obj, null, 2);
}

export const stubModel: ModelDef = {
	id: 'stub',
	label: 'Stub (dev)',
	teacherPicker: 'development',
	parse,
	serialize,
	example: { value: 'hello' }
};
