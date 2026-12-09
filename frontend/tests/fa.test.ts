/**
 * Tests for the parser and simulator in src/lib/fa.ts Run with `npm test` (Node's
 * built-in test runner and type stripping)
 */

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { EPSILON, formatTrace, parseFA, serializeFA, simulateFA } from '../src/lib/fa.ts';

const DFA_TEXT = `Sigma = a b
Q = q0 q1
start = q0
F = q1
q0 a q0
q0 b q1
q1 a q0
q1 b q1`;

const NFA_TEXT = `Sigma = a b
Q = p q r
start = p
F = r
p eps q
q a q r
q b q
r b r`;

function errors(text: string, kind: 'dfa' | 'nfa' = 'dfa'): string[] {
	return parseFA(text, kind).errors;
}

describe('parseFA', () => {
	it('accepts a complete DFA', () => {
		assert.deepEqual(errors(DFA_TEXT), []);
	});

	it('requires complete DFAs but not NFAs', () => {
		const partial = DFA_TEXT.replace('q1 b q1', '');
		assert.ok(errors(partial).some((e) => e.includes("Missing transition from 'q1' on 'b'")));
		assert.deepEqual(errors(partial, 'nfa'), []);
	});

	it('rejects ε and several targets in a DFA', () => {
		assert.ok(errors(DFA_TEXT + '\nq0 eps q1').some((e) => e.includes('only allowed in an NFA')));
		assert.ok(errors(DFA_TEXT.replace('q0 a q0', 'q0 a q0 q1')).length > 0);
	});

	it('parses NFA ε-moves and multiple targets', () => {
		const { sketch, errors: errs } = parseFA(NFA_TEXT, 'nfa');
		assert.deepEqual(errs, []);
		assert.deepEqual(sketch!.transitions.p[EPSILON], ['q']);
		assert.deepEqual(sketch!.transitions.q.a, ['q', 'r']);
	});

	it('reports redeclared headers and duplicate names', () => {
		assert.ok(errors(DFA_TEXT + '\nQ = q0').some((e) => e.includes("'Q' was already declared")));
		assert.ok(
			errors(DFA_TEXT.replace('Q = q0 q1', 'Q = q0 q1 q1')).some((e) =>
				e.includes("Duplicate state 'q1'")
			)
		);
		assert.ok(
			errors(DFA_TEXT.replace('Sigma = a b', 'Sigma = a b a')).some((e) =>
				e.includes("Duplicate alphabet symbol 'a'")
			)
		);
	});

	it('suggests a missing equals sign', () => {
		assert.ok(
			errors(DFA_TEXT.replace('F = q1', 'F q1')).some((e) => e.includes("did you mean 'F = ...'"))
		);
	});

	it('round-trips an NFA through serializeFA', () => {
		const { sketch } = parseFA(NFA_TEXT, 'nfa');
		const again = parseFA(serializeFA(sketch!, 'nfa'), 'nfa');
		assert.deepEqual(again.errors, []);
		assert.deepEqual(again.sketch, sketch);
	});

	it('still sketches an incomplete definition for the live diagram', () => {
		const { sketch, errors: errs } = parseFA('q0 a q1\n', 'dfa');
		assert.ok(errs.length > 0);
		assert.deepEqual(sketch!.states, ['q0', 'q1']);
	});
});

describe('simulateFA', () => {
	it('records the DFA path and edges', () => {
		const { sketch } = parseFA(DFA_TEXT, 'dfa');
		const run = simulateFA({ ...sketch!, initialState: 'q0' }, 'ab', 'dfa');
		assert.equal(run.accepted, true);
		assert.deepEqual(
			run.steps.map((s) => s.states),
			[['q0'], ['q0'], ['q1']]
		);
		assert.deepEqual(run.steps[2].edges, [['q0', 'q1']]);
		assert.equal(formatTrace(run, 'ab', 'dfa'), 'q0 →a q0 →b q1');
	});

	it('stops a DFA run at a missing transition', () => {
		const { sketch } = parseFA('Sigma = a\nQ = q0\nstart = q0\nF = q0\n', 'dfa');
		const run = simulateFA({ ...sketch!, initialState: 'q0' }, 'a', 'dfa');
		assert.equal(run.stuck, true);
		assert.equal(run.accepted, false);
	});

	it('follows ε-closures in an NFA', () => {
		const { sketch } = parseFA(NFA_TEXT, 'nfa');
		const run = simulateFA({ ...sketch!, initialState: 'p' }, 'ab', 'nfa');
		assert.equal(run.accepted, true);
		assert.deepEqual(run.steps[0].states.sort(), ['p', 'q']);
		assert.deepEqual(run.steps[0].edges, [['p', 'q']]);
		assert.deepEqual(run.steps[2].states.sort(), ['q', 'r']);
		assert.equal(formatTrace(run, 'ab', 'nfa'), '{p, q} →a {q, r} →b {q, r}');
	});
});
