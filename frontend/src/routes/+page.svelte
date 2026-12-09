<script lang="ts">
	import { resolve } from '$app/paths';
	import { getModel } from '$lib/models';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>Exercises — Automata Tool</title>
	<meta
		name="description"
		content="Practice building finite automata (DFAs and NFAs) with interactive exercises."
	/>
</svelte:head>

<h1>Exercises</h1>

{#if data.exercises.length === 0}
	<p class="empty">No exercises yet.</p>
{:else}
	<ul class="exercise-list">
		{#each data.exercises as ex (ex.id)}
			<li>
				<a href={resolve('/exercise/[id]', { id: ex.id })}>{ex.title}</a>
				<span class="kind">{getModel(ex.exercise_type)?.label ?? ex.exercise_type}</span>
				<p>{ex.prompt}</p>
			</li>
		{/each}
	</ul>
{/if}

<style>
	h1 {
		font-size: 20px;
		font-weight: 600;
		margin-bottom: 20px;
	}

	.empty {
		font-size: 14px;
		color: var(--fg-muted);
	}

	.exercise-list {
		list-style: none;
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.exercise-list li {
		border: 1px solid var(--border);
		border-radius: var(--radius);
		padding: 14px 16px;
		background: var(--surface);
	}

	.exercise-list a {
		font-weight: 500;
		font-size: 15px;
	}

	.kind {
		margin-left: 8px;
		font-size: 11px;
		font-weight: 600;
		letter-spacing: 0.04em;
		color: var(--fg-muted);
		border: 1px solid var(--border);
		border-radius: 3px;
		padding: 0 5px;
	}

	.exercise-list p {
		font-size: 14px;
		color: var(--fg-muted);
		margin-top: 4px;
	}
</style>
