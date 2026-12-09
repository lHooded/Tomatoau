/**
 * NFA exercise type, allowing multiple targets per symbol and missing transitions and
 * epsilon transitions.
 */

import { finiteAutomatonModel } from './finite-automaton';

export const nfaModel = finiteAutomatonModel('nfa', 'NFA', {
	states: ['s0', 's1', 's2'],
	inputSymbols: ['a', 'b'],
	transitions: {
		s0: { a: ['s0', 's1'], b: ['s0'] },
		s1: { b: ['s2'] }
	},
	initialState: 's0',
	finalStates: ['s2']
});
