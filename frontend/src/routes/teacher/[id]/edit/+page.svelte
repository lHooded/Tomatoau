<script lang="ts">
	import { untrack } from 'svelte';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { fetchTeacherExercise, patchTeacherExercise } from '$lib/api';
	import ModelEditor from '$lib/components/ModelEditor.svelte';
	import { getModel } from '$lib/models';
	import type { PageProps } from './$types';

	let { params }: PageProps = $props();

	let id = $state('');
	let exerciseType = $state('dfa');
	let title = $state('');
	let prompt = $state('');
	let solutionText = $state('');
	let visibleToStudents = $state(false);
	let markable = $state(false);
	let maxScore = $state('1');
	let loading = $state(true);
	let error = $state('');
	let pending = $state(false);
	let ready = $state(false);

	const model = $derived(getModel(exerciseType));
	const solutionParse = $derived(model ? model.parse(solutionText) : { object: null, errors: [] });

	async function loadExercise() {
		loading = true;
		error = '';
		ready = false;
		try {
			const data = await fetchTeacherExercise(params.id);
			if (!data.is_owner) {
				error = "You don't own this exercise.";
				return;
			}
			const m = getModel(data.exercise_type);
			if (!m) {
				error = `Unsupported exercise type “${data.exercise_type}”.`;
				return;
			}
			if (!data.solution) {
				throw new Error('Exercise solution is missing.');
			}
			id = data.id;
			exerciseType = data.exercise_type;
			title = data.title;
			prompt = data.prompt;
			solutionText = m.serialize(data.solution);
			visibleToStudents = data.visible_to_students;
			markable = data.max_score != null;
			maxScore = data.max_score != null ? String(data.max_score) : '1';
			ready = true;
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to load exercise.';
		} finally {
			loading = false;
		}
	}

	// Note that this is loaded in an effect rather than afterNavigate - that won't be
	// called on a direct load to this route since the teacher layout component only
	// renders this component once it knows if the user is signed in or not (which is after
	// the initial navigation has finished).
	$effect(() => {
		void params.id; // reload when moving between exercises
		untrack(() => void loadExercise());
	});

	async function handleSubmit(e: Event) {
		e.preventDefault();
		error = '';

		if (!model || !solutionParse.object) {
			error = `Fix the solution ${model?.label ?? ''} errors before saving.`;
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
			await patchTeacherExercise(id, {
				title: title.trim(),
				prompt: prompt.trim(),
				solution: solutionParse.object,
				visible_to_students: visibleToStudents,
				max_score
			});
			await goto(resolve('/teacher'));
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to save exercise.';
		} finally {
			pending = false;
		}
	}
</script>

<svelte:head>
	<title>Edit exercise — Automata Tool</title>
</svelte:head>

<h1>Edit exercise</h1>

{#if loading}
	<p class="muted">Loading…</p>
{:else if !ready || !model}
	<p class="form-error" role="alert">{error}</p>
{:else}
	<form class="stacked-form" onsubmit={handleSubmit}>
		<label>
			ID
			<input type="text" value={id} readonly />
		</label>

		<label>
			Type
			<input type="text" value={model.label} readonly />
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
			<ModelEditor {model} bind:text={solutionText} inputId="edit-solution-input" />
		</div>

		<label class="check-row">
			<input type="checkbox" bind:checked={visibleToStudents} disabled={pending} />
			<span>Visible to students</span>
		</label>

		<label class="check-row">
			<input type="checkbox" bind:checked={markable} disabled={pending} />
			<span>Markable</span>
		</label>

		{#if markable}
			<label>
				Number of marks (max score)
				<input
					type="number"
					bind:value={maxScore}
					min="0.1"
					step="any"
					required
					disabled={pending}
				/>
			</label>
		{/if}

		{#if error}
			<p class="form-error" role="alert">{error}</p>
		{/if}

		<div class="form-actions">
			<button type="submit" class="primary" disabled={pending || !solutionParse.object}>
				{pending ? 'Saving…' : 'Save changes'}
			</button>
			<a href={resolve('/teacher')}>Cancel</a>
		</div>
	</form>
{/if}

<style>
	h1 {
		font-size: 20px;
		font-weight: 600;
		margin-bottom: 20px;
	}

	.muted {
		font-size: 14px;
		color: var(--fg-muted);
	}

	label input[readonly] {
		font-family: var(--mono);
		font-size: 13px;
		color: var(--fg-muted);
		background: var(--bg);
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
</style>
