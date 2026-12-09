<script lang="ts">
	import ExerciseWorkspace from '$lib/components/ExerciseWorkspace.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>{data.exercise.title} — Automata Tool</title>
	<meta name="description" content={data.exercise.prompt} />
</svelte:head>

<div class="exercise">
	<h1>{data.exercise.title}</h1>
	<p class="prompt">{data.exercise.prompt}</p>

	{#key data.exercise.id}
		<ExerciseWorkspace exercise={data.exercise} />
	{/key}
</div>

<style>
	.exercise {
		display: flex;
		flex-direction: column;
		gap: 12px;
	}

	h1 {
		font-size: 20px;
		font-weight: 600;
	}

	.prompt {
		font-size: 15px;
		color: var(--fg-muted);
	}
</style>
