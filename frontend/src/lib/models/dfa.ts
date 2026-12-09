/** The DFA exercise type. */

import { finiteAutomatonModel } from './finite-automaton';

export const dfaModel = finiteAutomatonModel('dfa', 'DFA', {
	states: ['s0', 's1'],
	inputSymbols: ['a', 'b'],
	transitions: {
		s0: { a: ['s0'], b: ['s1'] },
		s1: { a: ['s0'], b: ['s1'] }
	},
	initialState: 's0',
	finalStates: ['s1']
});
