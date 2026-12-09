<script lang="ts">
	import { onMount } from 'svelte';
	import { resolve } from '$app/paths';
	import {
		fetchTeacherExercises,
		patchTeacherExercise,
		type TeacherExerciseListItem
	} from '$lib/api';

	let exercises = $state<TeacherExerciseListItem[]>([]);
	let loading = $state(true);
	let error = $state('');
	let togglingId = $state<string | null>(null);

	async function loadExercises() {
		loading = true;
		error = '';
		try {
			exercises = await fetchTeacherExercises();
		} catch (err) {
			exercises = [];
			error = err instanceof Error ? err.message : 'Failed to load exercises.';
		} finally {
			loading = false;
		}
	}

	// Load on mount rather than afterNavigate: when loading the page directly (e.g., via
	// URL), the teacher layout only mounts the page once sign-in status is known (which
	// happens after initial navigation completes), so `afterNavigate` would not trigger.
	onMount(() => {
		void loadExercises();
	});

	async function toggleVisibility(ex: TeacherExerciseListItem) {
		if (!ex.is_owner) return;
		togglingId = ex.id;
		error = '';
		try {
			const updated = await patchTeacherExercise(ex.id, {
				visible_to_students: !ex.visible_to_students
			});
			exercises = exercises.map((e) =>
				e.id === ex.id
					? {
							id: updated.id,
							title: updated.title,
							exercise_type: updated.exercise_type,
							is_owner: updated.is_owner,
							visible_to_students: updated.visible_to_students,
							max_score: updated.max_score,
							solution_revision: updated.solution_revision
						}
					: e
			);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to update visibility.';
		} finally {
			togglingId = null;
		}
	}
</script>

<svelte:head>
	<title>Teacher — Automata Tool</title>
</svelte:head>

<h1>Teacher exercises</h1>

{#if loading}
	<p class="muted">Loading…</p>
{:else}
	{#if error}
		<p class="form-error" role="alert">{error}</p>
	{/if}

	<p class="toolbar">
		<a href={resolve('/teacher/new')} class="primary-link">Create exercise</a>
	</p>

	{#if exercises.length === 0}
		<p class="muted">
			No exercises yet.
			<a href={resolve('/teacher/new')}>Create your first exercise</a>.
		</p>
	{:else}
		<ul class="exercise-list">
			{#each exercises as ex (ex.id)}
				<li>
					{#if ex.visible_to_students}
						<a class="title" href={resolve('/exercise/[id]', { id: ex.id })}>{ex.title}</a>
					{:else}
						<span class="title">{ex.title}</span>
					{/if}
					<p class="meta">
						<span class="id">{ex.id}</span>
						·
						<span class={{ badge: true, hidden: !ex.visible_to_students }}>
							{ex.visible_to_students ? 'Visible' : 'Hidden'}
						</span>
						{#if ex.max_score != null}
							· <span>{ex.max_score} marks</span>
						{:else}
							· <span>Not markable</span>
						{/if}
						· <a href={resolve('/teacher/[id]/review', { id: ex.id })}>Review</a>
						{#if ex.is_owner}
							· <a href={resolve('/teacher/[id]/edit', { id: ex.id })}>Edit</a>
							·
							<button
								type="button"
								class="linkish"
								disabled={togglingId === ex.id}
								onclick={() => void toggleVisibility(ex)}
							>
								{ex.visible_to_students ? 'Hide from students' : 'Show to students'}
							</button>
						{/if}
					</p>
				</li>
			{/each}
		</ul>
	{/if}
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

	.toolbar {
		margin-bottom: 16px;
		font-size: 14px;
		font-weight: 500;
	}

	.primary-link {
		font-weight: 600;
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

	.exercise-list .title {
		font-weight: 500;
		font-size: 15px;
	}

	.meta {
		font-size: 13px;
		color: var(--fg-muted);
		margin-top: 4px;
	}

	.id {
		font-family: var(--mono);
		font-size: 12px;
	}

	.badge.hidden {
		color: var(--error);
	}

	.linkish {
		border: none;
		background: none;
		padding: 0;
		color: var(--accent);
		font-size: inherit;
		text-decoration: underline;
		cursor: pointer;
	}

	.linkish:hover {
		border: none;
		color: var(--accent-hover);
	}

	.linkish:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}
</style>
