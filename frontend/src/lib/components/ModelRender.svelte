<script lang="ts">
	import type { ModelDef, RunStep } from '$lib/models';

	interface Props {
		model: ModelDef;
		/** Diagram payload (may be incomplete). Null if nothing to draw. */
		object: Record<string, unknown> | null;
		/** States and edges to highlight (eg one step of a test run) */
		highlight?: RunStep | null;
	}

	let { model, object, highlight = null }: Props = $props();

	/**
	 * This counter gets incremented every time the SVG is rendered to ensure the highlight
	 * effect re-applies itself.
	 */
	let rendered = $state(0);

	let host: HTMLDivElement | undefined = $state();
	let status: 'empty' | 'loading' | 'ready' | 'error' = $state('empty');
	let errorMsg = $state('');

	$effect(() => {
		const el = host;
		const obj = object;
		const toDiagram = model.toDiagram;

		if (!el) return;

		el.replaceChildren();
		if (!obj || !toDiagram) {
			status = 'empty';
			errorMsg = '';
			return;
		}

		status = 'loading';
		errorMsg = '';
		let cancelled = false;

		(async () => {
			try {
				const { instance } = await import('@viz-js/viz');
				const viz = await instance();
				if (cancelled) return;
				const svg = viz.renderSVGElement(toDiagram(obj));
				if (cancelled) return;
				svg.setAttribute('role', 'img');
				svg.setAttribute('aria-label', `${model.label} diagram`);
				el.replaceChildren(svg);
				status = 'ready';
				rendered += 1;
			} catch (err) {
				if (cancelled) return;
				status = 'error';
				errorMsg = err instanceof Error ? err.message : String(err);
			}
		})();

		return () => {
			cancelled = true;
		};
	});

	// Graphviz sets the title of each node to the state name and of each edge to
	// "from->to"
	$effect(() => {
		void rendered;
		const el = host;
		if (!el) return;
		const states = new Set(highlight?.states ?? []);
		const edges = new Set((highlight?.edges ?? []).map(([from, to]) => `${from}->${to}`));
		for (const g of el.querySelectorAll('g.node, g.edge')) {
			const title = g.querySelector('title')?.textContent ?? '';
			const on = g.classList.contains('node') ? states.has(title) : edges.has(title);
			g.classList.toggle('hl', on);
		}
	});
</script>

<div class="render">
	{#if status === 'empty'}
		<p class="hint">Add states or transitions to see a diagram.</p>
	{:else if status === 'loading'}
		<p class="hint">Drawing diagram...</p>
	{:else if status === 'error'}
		<p class="err" role="alert">Couldn't draw diagram: {errorMsg}</p>
	{/if}
	<div class="svg-host" class:hidden={status !== 'ready'} bind:this={host}></div>
</div>

<style>
	.render {
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
		padding: 12px;
		min-height: 120px;
		overflow: auto;
	}

	.hint,
	.err {
		margin: 0;
		font-size: 13px;
		color: var(--fg-muted);
	}

	.err {
		color: var(--danger, #b91c1c);
	}

	.svg-host {
		display: flex;
		justify-content: center;
		align-items: center;
	}

	.svg-host.hidden {
		display: none;
	}

	.svg-host :global(svg) {
		max-width: 100%;
		height: auto;
	}

	.svg-host :global(g.node.hl ellipse) {
		fill: var(--highlight-fill);
		stroke: var(--highlight-stroke);
		stroke-width: 2px;
	}

	.svg-host :global(g.edge.hl path) {
		stroke: var(--highlight-stroke);
		stroke-width: 2.5px;
	}

	.svg-host :global(g.edge.hl polygon) {
		fill: var(--highlight-stroke);
		stroke: var(--highlight-stroke);
	}

	.svg-host :global(g.edge.hl text) {
		fill: var(--highlight-stroke);
		font-weight: 700;
	}

	.svg-host :global(g.node ellipse),
	.svg-host :global(g.edge path) {
		transition:
			fill 0.15s,
			stroke 0.15s;
	}
</style>
