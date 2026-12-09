/**
 * Converts a finite automaton sketch (DFA or NFA, possibly incomplete) to Graphviz DOT.
 * Layout: left-to-right `dot` ranking along a BFS tree from the start state, with
 * invisible chains to line up unreachable or isolated states. Graphviz titles each SVG
 * node with the state name and each edge with `from->to`, which ModelRender uses to
 * highlight a run.
 */

import { EPSILON, type FaSketch } from '$lib/fa';

function escape(s: string): string {
	return s.replace(/\\/g, '\\\\').replace(/"/g, '\\"');
}

function id(name: string): string {
	if (/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) return name;
	return `"${escape(name)}"`;
}

type Bundle = { from: string; to: string; symbols: string[] };

/** Every edge, with symbols that share a from→to pair merged into one label. */
function transitionBundles(sketch: FaSketch): Bundle[] {
	const bundles = new Map<string, Bundle>();
	const stateSet = new Set(sketch.states);
	for (const from of sketch.states) {
		for (const [sym, targets] of Object.entries(sketch.transitions[from] ?? {})) {
			for (const to of targets) {
				if (!stateSet.has(to)) continue;
				const key = `${from}\0${to}`;
				const label = sym === EPSILON ? 'ε' : sym;
				const existing = bundles.get(key);
				if (!existing) bundles.set(key, { from, to, symbols: [label] });
				else if (!existing.symbols.includes(label)) existing.symbols.push(label);
			}
		}
	}
	return [...bundles.values()];
}

/** BFS tree edges from the start state, and the states it never reaches. */
function bfsLayout(bundles: Bundle[], states: string[], start: string) {
	const out = new Map<string, string[]>();
	for (const { from, to } of bundles) out.set(from, [...(out.get(from) ?? []), to]);

	const treeEdges = new Set<string>();
	const seen = new Set([start]);
	const queue = [start];
	while (queue.length > 0) {
		const from = queue.shift()!;
		for (const to of out.get(from) ?? []) {
			if (seen.has(to)) continue;
			seen.add(to);
			treeEdges.add(`${from}\0${to}`);
			queue.push(to);
		}
	}
	return { treeEdges, unreachable: states.filter((s) => !seen.has(s)) };
}

/** Invisible chain so Graphviz ranks states left-to-right. */
function invisChain(states: string[], lines: string[], attachFrom?: string): void {
	let prev = attachFrom;
	for (const state of states) {
		if (prev !== undefined) {
			lines.push(`  ${id(prev)} -> ${id(state)} [style=invis, minlen=2];`);
		}
		prev = state;
	}
}

function edgeLine(b: Bundle, extra: string[] = []): string {
	const attrs = [`label="${b.symbols.map(escape).join(',')}"`, ...extra];
	return `  ${id(b.from)} -> ${id(b.to)} [${attrs.join(', ')}];`;
}

export function faToDot(sketch: FaSketch): string {
	const finals = new Set(sketch.finalStates);
	const start =
		sketch.initialState && sketch.states.includes(sketch.initialState) ? sketch.initialState : null;
	const bundles = transitionBundles(sketch);

	const lines = [
		'digraph {',
		'  bgcolor="transparent";',
		'  rankdir=LR;',
		'  ranksep=0.2;',
		'  node [fontname="Helvetica", fontsize=12];',
		'  edge [fontname="Helvetica", fontsize=11, arrowsize=0.85];'
	];

	if (start) lines.push('  __start [shape=point, label="", group=start];');
	for (const state of sketch.states) {
		const shape = finals.has(state) ? 'doublecircle' : 'circle';
		const group = state === start ? ', group=start' : '';
		lines.push(`  ${id(state)} [shape=${shape}${group}];`);
	}

	if (start) {
		lines.push(`  __start -> ${id(start)} [arrowsize=0.5];`);
		const { treeEdges, unreachable } = bfsLayout(bundles, sketch.states, start);
		for (const b of bundles) {
			if (b.from === b.to) lines.push(edgeLine(b));
			else if (treeEdges.has(`${b.from}\0${b.to}`)) lines.push(edgeLine(b, ['minlen=2']));
			else lines.push(edgeLine(b, ['constraint=false']));
		}
		invisChain(unreachable, lines, start);
	} else {
		for (const b of bundles) lines.push(edgeLine(b, b.from === b.to ? [] : ['minlen=2']));
		const touched = new Set(bundles.flatMap((b) => [b.from, b.to]));
		invisChain(
			sketch.states.filter((s) => !touched.has(s)),
			lines
		);
	}

	lines.push('}');
	return lines.join('\n');
}
