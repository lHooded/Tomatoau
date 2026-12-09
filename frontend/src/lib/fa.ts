/**
 * Finite Automaton format (DFA and NFA): parse, serialize, simulate.
 *
 * This operates purely in the browser to give instant feedback to the student, while
 * the backend re-validates everything on submit.
 *
 * Format:
 *   Sigma = a b
 *   Q = q0 q1
 *   start = q0
 *   F = q1
 *   q0 a q0
 *   q0 b q1       (NFA: multiple targets, "q0 a q0 q1", or repeat the line)
 *   q1 eps q0     (NFA: ε-transition, written eps / epsilon / ε)
 *
 * Transitions are always stored as from → symbol → [targets]. A DFA has exactly one
 * target per (state, symbol) and must be complete.
 */

export type FaKind = 'dfa' | 'nfa';

export const EPSILON = 'ε';

/** Best-effort structure for live diagrams and testing (may be incomplete) */
export interface FaSketch {
	states: string[];
	inputSymbols: string[];
	transitions: Record<string, Record<string, string[]>>;
	initialState: string | null;
	finalStates: string[];
}

/** A valid automaton (all validations have passed). */
export type FiniteAutomaton = FaSketch & { initialState: string };

export interface ParseResult {
	/** Only null when we don't have anything to draw. */
	sketch: FaSketch | null;
	/** It is only empty if there is a valid, complete automaton of the specified type. */
	errors: string[];
}

/** A step of a run, with the current states and edges taken to get to them. */
export interface SimulationStep {
	states: string[];
	edges: [string, string][];
}

export interface SimulationResult {
	accepted: boolean;
	steps: SimulationStep[];
	/** DFA only, we stopped as a transition was missing. */
	stuck: boolean;
}

/** Normalise epsilon spellings. All other tokens unchanged. */
export function normalizeSymbol(raw: string): string {
	const lower = raw.toLowerCase();
	if (raw === EPSILON || lower === 'eps' || lower === 'epsilon') return EPSILON;
	return raw;
}

const HEADERS = ['sigma', 'q', 'start', 'f'] as const;
type Header = (typeof HEADERS)[number];
const HEADER_NAMES: Record<Header, string> = { sigma: 'Sigma', q: 'Q', start: 'start', f: 'F' };

export function parseFA(text: string, kind: FaKind): ParseResult {
	const isNfa = kind === 'nfa';
	const errors: string[] = [];

	const decl: Record<Header, string[] | null> = { sigma: null, q: null, start: null, f: null };
	const transitions: Record<string, Record<string, string[]>> = {};
	const lines = text.split('\n');

	for (let i = 0; i < lines.length; i++) {
		const line = lines[i].trim();
		if (line === '' || line.startsWith('#')) continue;
		const lineNum = i + 1;

		const eqIdx = line.indexOf('=');
		if (eqIdx !== -1) {
			const key = line.slice(0, eqIdx).trim().toLowerCase();
			const values = line
				.slice(eqIdx + 1)
				.trim()
				.split(/\s+/)
				.filter((v) => v !== '');

			if ((HEADERS as readonly string[]).includes(key)) {
				const header = key as Header;
				if (decl[header] !== null) {
					errors.push(`Line ${lineNum}: '${HEADER_NAMES[header]}' was already declared`);
				} else if (header === 'start' && values.length !== 1) {
					errors.push(`Line ${lineNum}: 'start' must have exactly one state`);
				} else {
					decl[header] = values;
				}
			} else {
				errors.push(`Line ${lineNum}: unknown header '${key}'`);
			}
			continue;
		}

		const parts = line.split(/\s+/);
		const stillEditing = i === lines.length - 1 && !text.endsWith('\n');

		if (isMissingEqualsHeader(parts[0], decl)) {
			if (parts.length > 1) {
				errors.push(`Line ${lineNum}: did you mean '${parts[0]} = ...'? Declarations need an '='.`);
			}
			continue;
		}

		if (parts.length < 3 || (!isNfa && parts.length !== 3)) {
			if (!stillEditing) {
				errors.push(
					isNfa
						? `Line ${lineNum}: transitions look like 'from-state symbol to-state…' (got '${line}')`
						: `Line ${lineNum}: transitions look like 'from-state symbol to-state' (got '${line}')`
				);
			}
			continue;
		}

		const src = parts[0];
		const sym = normalizeSymbol(parts[1]);
		const targets = parts.slice(2);

		if (!isNfa && sym === EPSILON) {
			errors.push(`Line ${lineNum}: ε-transitions are only allowed in an NFA`);
			continue;
		}

		transitions[src] ??= {};
		transitions[src][sym] ??= [];
		const existing = transitions[src][sym];

		for (const dst of targets) {
			if (!isNfa && existing.length > 0) {
				errors.push(`Line ${lineNum}: duplicate transition from '${src}' on '${sym}'`);
				break;
			}
			if (existing.includes(dst)) {
				errors.push(`Line ${lineNum}: duplicate transition from '${src}' on '${sym}' to '${dst}'`);
				continue;
			}
			existing.push(dst);
		}
	}

	const inputSymbols = decl.sigma;
	const states = decl.q;
	const initialState = decl.start?.[0] ?? null;
	const finalStates = decl.f;

	if (inputSymbols === null) errors.push("Missing 'Sigma' declaration");
	if (states === null) errors.push("Missing 'Q' declaration");
	if (initialState === null) errors.push("Missing 'start' declaration");
	if (finalStates === null) errors.push("Missing 'F' declaration");

	for (const sym of inputSymbols ?? []) {
		if (normalizeSymbol(sym) === EPSILON) {
			errors.push("Sigma must not include ε; write ε-transitions as 'q eps q2'");
		} else if (sym.length !== 1) {
			errors.push(`Alphabet symbols must be single characters; got '${sym}'`);
		}
	}
	reportDuplicates(inputSymbols, 'alphabet symbol', 'Sigma', errors);
	reportDuplicates(states, 'state', 'Q', errors);
	reportDuplicates(finalStates, 'accepting state', 'F', errors);

	const stateSet = new Set(states ?? []);
	const symbolSet = new Set(inputSymbols ?? []);

	if (states !== null) {
		if (initialState !== null && !stateSet.has(initialState)) {
			errors.push(`Initial state '${initialState}' is not in Q`);
		}
		for (const f of finalStates ?? []) {
			if (!stateSet.has(f)) errors.push(`Accepting state '${f}' is not in Q`);
		}
		for (const [src, map] of Object.entries(transitions)) {
			if (!stateSet.has(src)) errors.push(`Transition source '${src}' is not in Q`);
			for (const [sym, targets] of Object.entries(map)) {
				if (sym !== EPSILON && inputSymbols !== null && !symbolSet.has(sym)) {
					errors.push(`Symbol '${sym}' in transition from '${src}' is not in Sigma`);
				}
				for (const dst of targets) {
					if (!stateSet.has(dst)) errors.push(`Transition target '${dst}' is not in Q`);
				}
			}
		}
	}

	if (!isNfa && states !== null && inputSymbols !== null) {
		for (const state of states) {
			for (const sym of inputSymbols) {
				if (!transitions[state]?.[sym]?.length) {
					errors.push(`Missing transition from '${state}' on '${sym}'`);
				}
			}
		}
	}

	return {
		sketch: buildSketch(states, inputSymbols, initialState, finalStates, transitions),
		errors
	};
}

function reportDuplicates(
	values: string[] | null,
	what: string,
	header: string,
	errors: string[]
): void {
	const seen = new Set<string>();
	for (const v of values ?? []) {
		if (seen.has(v)) errors.push(`Duplicate ${what} '${v}' in ${header}`);
		seen.add(v);
	}
}

/** True when the line looks like a header with a missing '='. */
function isMissingEqualsHeader(first: string, decl: Record<Header, string[] | null>): boolean {
	const key = first.toLowerCase();
	if (!(HEADERS as readonly string[]).includes(key)) return false;
	if (decl[key as Header] !== null) return false;
	// If the line's first token is a declared state named Q, start, F or Sigma, treat the
	// line as a transition.
	if (decl.q?.includes(first)) return false;
	return true;
}

function buildSketch(
	states: string[] | null,
	inputSymbols: string[] | null,
	initialState: string | null,
	finalStates: string[] | null,
	transitions: Record<string, Record<string, string[]>>
): FaSketch | null {
	const stateSet = new Set<string>(states ?? []);
	for (const [src, map] of Object.entries(transitions)) {
		stateSet.add(src);
		for (const targets of Object.values(map)) for (const dst of targets) stateSet.add(dst);
	}
	if (initialState) stateSet.add(initialState);
	for (const f of finalStates ?? []) stateSet.add(f);

	if (stateSet.size === 0) return null;

	// List states in declared Q order, then append any extra states found.
	const ordered = [...new Set([...(states ?? []), ...stateSet])];

	return {
		states: ordered,
		inputSymbols: inputSymbols ?? [],
		transitions,
		initialState,
		finalStates: (finalStates ?? []).filter((s) => stateSet.has(s))
	};
}

/** The automaton if the parse was successful (i.e. no errors). */
export function sketchAsAutomaton(
	sketch: FaSketch | null,
	errors: string[]
): FiniteAutomaton | null {
	if (!sketch || errors.length > 0 || sketch.initialState === null) return null;
	return sketch as FiniteAutomaton;
}

/** Serialise an automaton back to the text format. */
export function serializeFA(fa: FaSketch, kind: FaKind): string {
	const lines = [
		`Sigma = ${fa.inputSymbols.join(' ')}`,
		`Q = ${fa.states.join(' ')}`,
		`start = ${fa.initialState ?? ''}`,
		`F = ${fa.finalStates.join(' ')}`
	];
	const symbols = kind === 'nfa' ? [...fa.inputSymbols, EPSILON] : fa.inputSymbols;
	for (const state of fa.states) {
		for (const sym of symbols) {
			const targets = fa.transitions[state]?.[sym] ?? [];
			if (targets.length === 0) continue;
			const shown = sym === EPSILON ? 'eps' : sym;
			lines.push(`${state} ${shown} ${targets.join(' ')}`);
		}
	}
	return lines.join('\n');
}

/** The states reachable via ε-moves and the ε-edges that lead to those states. */
function epsilonClosure(
	seeds: Iterable<string>,
	transitions: FaSketch['transitions']
): { states: Set<string>; edges: [string, string][] } {
	const states = new Set(seeds);
	const edges: [string, string][] = [];
	const stack = [...states];
	while (stack.length > 0) {
		const s = stack.pop()!;
		for (const t of transitions[s]?.[EPSILON] ?? []) {
			edges.push([s, t]);
			if (!states.has(t)) {
				states.add(t);
				stack.push(t);
			}
		}
	}
	return { states, edges };
}

/**
 * Run the DFA or NFA on the input. The steps are recorded, containing the current
 * states (including epsilon closure for an NFA) and the edges traversed. The DFA run
 * stops at the first missing transition and rejects.
 */
export function simulateFA(
	fa: Pick<FaSketch, 'transitions' | 'finalStates'> & { initialState: string },
	input: string,
	kind: FaKind
): SimulationResult {
	const { transitions } = fa;
	let current = new Set([fa.initialState]);
	const first: SimulationStep = { states: [fa.initialState], edges: [] };
	if (kind === 'nfa') {
		const closure = epsilonClosure(current, transitions);
		current = closure.states;
		first.states = [...current];
		first.edges = closure.edges;
	}
	const steps = [first];

	for (const ch of input) {
		const moved = new Set<string>();
		const edges: [string, string][] = [];
		for (const s of current) {
			for (const t of transitions[s]?.[ch] ?? []) {
				moved.add(t);
				edges.push([s, t]);
				if (kind === 'dfa') break;
			}
		}
		if (kind === 'dfa' && moved.size === 0) {
			return { accepted: false, steps, stuck: true };
		}
		if (kind === 'nfa') {
			const closure = epsilonClosure(moved, transitions);
			current = closure.states;
			edges.push(...closure.edges);
		} else {
			current = moved;
		}
		steps.push({ states: [...current], edges });
	}

	const accepted = [...current].some((s) => fa.finalStates.includes(s));
	return { accepted, steps, stuck: false };
}

/** Human readable form of the trace, such as "q0 →a q1 →b q2" or "{q0} →a {q0, q1}" */
export function formatTrace(result: SimulationResult, input: string, kind: FaKind): string {
	const label = (states: string[]) =>
		kind === 'dfa'
			? (states[0] ?? '?')
			: states.length
				? `{${[...states].sort().join(', ')}}`
				: '∅';
	let trace = result.steps
		.map((step, i) => (i === 0 ? label(step.states) : `→${input[i - 1]} ${label(step.states)}`))
		.join(' ');
	if (result.stuck) {
		trace += ` (no transition on '${input[result.steps.length - 1]}')`;
	} else if (kind === 'nfa' && result.steps.at(-1)!.states.length === 0) {
		trace += ' (no states left)';
	}
	return trace;
}
