<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { createTeacherExercise, fetchMeta } from '$lib/api';
	import ModelEditor from '$lib/components/ModelEditor.svelte';
	import { getModel, pickerModels, type ModelDef } from '$lib/models';

	let types = $state<ModelDef[]>([getModel('dfa')!]);
	let exerciseType = $state('dfa');
	let id = $state('');
	let title = $state('');
	let prompt = $state('');
	let solutionText = $state(getModel('dfa')!.serialize(getModel('dfa')!.example));
	let visibleToStudents = $state(false);
	let markable = $state(true);
	let maxScore = $state('1');
	let error = $state('');
	let pending = $state(false);

	const model = $derived(getModel(exerciseType) ?? types[0]);
	const solutionParse = $derived(model.parse(solutionText));

	// The exercise types available in the picker are determined by the backend environment
	// (development-only types stay hidden in production).
	onMount(async () => {
		try {
			const meta = await fetchMeta();
			types = pickerModels(meta.app_env);
			if (!types.some((t) => t.id === exerciseType) && types[0]) {
				setType(types[0].id);
			}
		} catch {
			// If /meta cannot be reached, present the production set.
			types = pickerModels('production');
		}
	});

	function setType(next: string) {
		exerciseType = next;
		const m = getModel(next);
		if (m) solutionText = m.serialize(m.example);
	}

	async function handleSubmit(e: Event) {
		e.preventDefault();
		error = '';

		if (!solutionParse.object) {
			error = `Fix the solution ${model.label} errors before creating.`;
			return;
		}

		let max_score: number | null = null;
		if (markable) {
			const n = Number(maxScore);
			if (!Number.isFinite(n) || n <= 0) {
				error = 'Enter a positive number of marks, or uncheck Markable.';
				return;
			}
			max_score = n;
		}

		pending = true;
		try {
			await createTeacherExercise({
				id: id.trim(),
				title: title.trim(),
				prompt: prompt.trim(),
				solution: solutionParse.object,
				exercise_type: exerciseType,
				visible_to_students: visibleToStudents,
				max_score
			});
			await goto(resolve('/teacher'));
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to create exercise.';
		} finally {
			pending = false;
		}
	}
</script>

<svelte:head>
	<title>Create exercise — Automata Tool</title>
</svelte:head>

<h1>Create exercise</h1>

<form class="stacked-form" onsubmit={handleSubmit}>
	<label>
		Type
		<select
			value={exerciseType}
			onchange={(e) => setType(e.currentTarget.value)}
			disabled={pending || types.length <= 1}
		>
			{#each types as t (t.id)}
				<option value={t.id}>{t.label}</option>
			{/each}
		</select>
	</label>

	<label>
		ID (slug)
		<input
			type="text"
			bind:value={id}
			required
			pattern="[a-zA-Z0-9_-]+"
			placeholder="my-exercise"
			disabled={pending}
		/>
	</label>

	<label>
		Title
		<input type="text" bind:value={title} required disabled={pending} />
	</label>

	<label>
		Prompt
		<textarea bind:value={prompt} required rows={4} disabled={pending}></textarea>
	</label>

	<div class="solution-block">
		<span class="field-label">Solution</span>
		<ModelEditor {model} bind:text={solutionText} inputId="solution-input" />
	</div>

	<label class="check-row">
		<input type="checkbox" bind:checked={visibleToStudents} disabled={pending} />
		<span>Visible to students</span>
	</label>
	<p class="hint">New exercises are hidden until you make them visible.</p>

	<label class="check-row">
		<input type="checkbox" bind:checked={markable} disabled={pending} />
		<span>Markable</span>
	</label>

	{#if markable}
		<label>
			Number of marks (max score)
			<input type="number" bind:value={maxScore} min="0.1" step="any" required disabled={pending} />
		</label>
	{/if}

	{#if error}
		<p class="form-error" role="alert">{error}</p>
	{/if}

	<div class="form-actions">
		<button type="submit" class="primary" disabled={pending || !solutionParse.object}>
			{pending ? 'Creating…' : 'Create exercise'}
		</button>
		<a href={resolve('/teacher')}>Cancel</a>
	</div>
</form>

<style>
	h1 {
		font-size: 20px;
		font-weight: 600;
		margin-bottom: 20px;
	}

	.solution-block {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.field-label {
		font-size: 14px;
		font-weight: 500;
	}

	.check-row {
		flex-direction: row;
		align-items: center;
		gap: 10px;
		font-weight: 400;
	}

	.check-row input {
		width: auto;
	}

	.hint {
		font-size: 13px;
		color: var(--fg-muted);
		margin: -8px 0 0;
	}
</style>
