/**
 * Shared ModelDef for finite automata. The DFA and NFA exercise types only differ in
 * their parsing rules and the way that transitions are stored in the API: DFA
 * transitions are of the form `transitions[state][symbol] = "target"` NFA transitions
 * are of the form `transitions[state][symbol] = ["target", ...]`, where the empty
 * string `""` indicates an ε-transition.
 */

import {
	EPSILON,
	formatTrace,
	parseFA,
	serializeFA,
	simulateFA,
	sketchAsAutomaton,
	type FaKind,
	type FaSketch
} from '$lib/fa';
import { faToDot } from '$lib/fa-dot';
import type { ModelDef, ModelParseResult, StringTestResult } from './types';

type ApiObject = Record<string, unknown>;

function toApi(fa: FaSketch, kind: FaKind): ApiObject {
	const transitions: Record<string, Record<string, string | string[]>> = {};
	for (const [state, row] of Object.entries(fa.transitions)) {
		transitions[state] = {};
		for (const [sym, targets] of Object.entries(row)) {
			if (targets.length === 0) continue;
			if (kind === 'dfa') transitions[state][sym] = targets[0];
			else transitions[state][sym === EPSILON ? '' : sym] = targets;
		}
	}
	return {
		states: fa.states,
		input_symbols: fa.inputSymbols,
		transitions,
		initial_state: fa.initialState,
		final_states: fa.finalStates
	};
}

function fromApi(obj: ApiObject): FaSketch {
	const raw = (obj.transitions ?? {}) as Record<string, Record<string, string | string[]>>;
	const transitions: FaSketch['transitions'] = {};
	for (const [state, row] of Object.entries(raw)) {
		transitions[state] = {};
		for (const [sym, targets] of Object.entries(row ?? {})) {
			transitions[state][sym === '' ? EPSILON : sym] = Array.isArray(targets) ? targets : [targets];
		}
	}
	const initial = obj.initial_state;
	return {
		states: (obj.states as string[]) ?? [],
		inputSymbols: (obj.input_symbols as string[]) ?? [],
		transitions,
		initialState: typeof initial === 'string' ? initial : null,
		finalStates: (obj.final_states as string[]) ?? []
	};
}

export function finiteAutomatonModel(kind: FaKind, label: string, example: FaSketch): ModelDef {
	function parse(text: string): ModelParseResult {
		const { sketch, errors } = parseFA(text, kind);
		const automaton = sketchAsAutomaton(sketch, errors);
		return {
			object: automaton ? toApi(automaton, kind) : null,
			diagram: sketch ? toApi(sketch, kind) : null,
			errors
		};
	}

	function testString(obj: ApiObject, input: string): StringTestResult {
		const sketch = fromApi(obj);
		if (sketch.initialState === null) {
			return { accepted: false, error: 'Add a start state before testing.' };
		}
		// Only enforce Σ after it has been declared.
		if (sketch.inputSymbols.length > 0) {
			for (const ch of input) {
				if (!sketch.inputSymbols.includes(ch)) {
					return {
						accepted: false,
						error: `Character '${ch}' is not in Σ = {${sketch.inputSymbols.join(', ')}}.`
					};
				}
			}
		}
		const result = simulateFA({ ...sketch, initialState: sketch.initialState }, input, kind);
		return {
			accepted: result.accepted,
			trace: formatTrace(result, input, kind),
			steps: result.steps
		};
	}

	return {
		id: kind,
		label,
		teacherPicker: 'always',
		parse,
		serialize: (obj) => serializeFA(fromApi(obj), kind),
		testString,
		toDiagram: (obj) => faToDot(fromApi(obj)),
		example: toApi(example, kind)
	};
}
