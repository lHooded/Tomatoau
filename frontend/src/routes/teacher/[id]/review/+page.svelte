<script lang="ts">
	import { untrack } from 'svelte';
	import { resolve } from '$app/paths';
	import {
		fetchTeacherExercise,
		fetchTeacherSubmissions,
		fetchTeacherMarks,
		upsertTeacherMark,
		type TeacherExerciseDetail,
		type TeacherSubmission,
		type TeacherMark
	} from '$lib/api';
	import GradingResultView from '$lib/components/GradingResult.svelte';
	import { getModel } from '$lib/models';
	import type { PageProps } from './$types';

	let { params }: PageProps = $props();

	let exercise = $state<TeacherExerciseDetail | null>(null);
	let submissions = $state<TeacherSubmission[]>([]);
	let marks = $state<TeacherMark[]>([]);
	let loading = $state(true);
	let error = $state('');
	let markForms = $state<Record<string, { score: string | number; comment: string }>>({});
	let saveStatus = $state<Record<string, string>>({});
	let savingUserId = $state<string | null>(null);

	const marksByUserId = $derived(Object.fromEntries(marks.map((m) => [m.user_id, m])));
	const maxScore = $derived(exercise?.max_score ?? null);
	const model = $derived(exercise ? getModel(exercise.exercise_type) : null);
	const solutionText = $derived(safeSerialize(model, exercise?.solution ?? null));

	// Serialize stored JSON back into editor text, falling back to raw JSON
	// if the data doesn't match the current serializer (e.g. rows written
	// before a format change). One bad row should not break the whole page.
	// Only used for display.
	function safeSerialize(
		m: ReturnType<typeof getModel>,
		obj: Record<string, unknown> | null | undefined
	): string {
		if (!obj) return '';
		if (!m) return JSON.stringify(obj, null, 2);
		try {
			return m.serialize(obj);
		} catch {
			return JSON.stringify(obj, null, 2);
		}
	}

	function parseScore(raw: string | number, max: number): number | null {
		if (typeof raw === 'number') {
			if (!Number.isFinite(raw) || raw < 0 || raw > max) return null;
			return raw;
		}
		const trimmed = String(raw).trim();
		if (trimmed === '') return null;
		const n = Number(trimmed);
		if (!Number.isFinite(n) || n < 0 || n > max) return null;
		return n;
	}

	function initMarkForms(
		subs: TeacherSubmission[],
		byUserId: Record<string, TeacherMark>
	): Record<string, { score: string | number; comment: string }> {
		const forms: Record<string, { score: string | number; comment: string }> = {};
		for (const sub of subs) {
			const mark = byUserId[sub.user_id];
			forms[sub.user_id] = {
				score: mark != null ? mark.score : '',
				comment: mark?.comment ?? ''
			};
		}
		return forms;
	}

	function submissionText(sub: TeacherSubmission): string {
		return safeSerialize(model, sub.submission);
	}

	function markOnOlderAttempt(sub: TeacherSubmission): boolean {
		const mark = marksByUserId[sub.user_id];
		return mark != null && mark.based_on_submission_id !== sub.id;
	}

	async function load() {
		loading = true;
		error = '';
		try {
			const [ex, subs, loadedMarks] = await Promise.all([
				fetchTeacherExercise(params.id),
				fetchTeacherSubmissions(params.id),
				fetchTeacherMarks(params.id)
			]);
			const sorted = [...subs].sort((a, b) =>
				a.email.localeCompare(b.email, undefined, { sensitivity: 'base' })
			);
			exercise = ex;
			submissions = sorted;
			marks = loadedMarks;
			markForms = initMarkForms(sorted, Object.fromEntries(loadedMarks.map((m) => [m.user_id, m])));
			saveStatus = {};
		} catch (err) {
			exercise = null;
			submissions = [];
			marks = [];
			markForms = {};
			error = err instanceof Error ? err.message : 'Failed to load data.';
		} finally {
			loading = false;
		}
	}

	async function saveMark(sub: TeacherSubmission) {
		const form = markForms[sub.user_id];
		if (!form || maxScore == null) return;

		const score = parseScore(form.score, maxScore);
		if (score === null) {
			saveStatus = {
				...saveStatus,
				[sub.user_id]: `Enter a score between 0 and ${maxScore}.`
			};
			return;
		}

		savingUserId = sub.user_id;
		saveStatus = { ...saveStatus, [sub.user_id]: '' };

		try {
			const mark = await upsertTeacherMark(params.id, sub.user_id, {
				score,
				comment: form.comment || null,
				based_on_submission_id: sub.id
			});
			marks = marks.some((m) => m.user_id === sub.user_id)
				? marks.map((m) => (m.user_id === sub.user_id ? mark : m))
				: [...marks, mark];
			markForms = {
				...markForms,
				[sub.user_id]: {
					score: mark.score,
					comment: mark.comment ?? ''
				}
			};
			saveStatus = { ...saveStatus, [sub.user_id]: 'Saved' };
		} catch (err) {
			saveStatus = {
				...saveStatus,
				[sub.user_id]: err instanceof Error ? err.message : 'Failed to save mark.'
			};
		} finally {
			savingUserId = null;
		}
	}

	// This has to be loaded in an effect and not afterNavigate, since a direct load of the
	// page will only mount this component once it knows the sign-in status, which is after
	// the initial navigation.
	$effect(() => {
		void params.id; // reload when we switch exercises
		untrack(() => void load());
	});
</script>

<svelte:head>
	<title>Review — {exercise?.title ?? params.id} — Automata Tool</title>
</svelte:head>

{#if loading}
	<p class="muted">Loading…</p>
{:else if error}
	<p class="form-error" role="alert">{error}</p>
{:else if exercise}
	<h1>Review: {exercise.title}</h1>

	<p class="toolbar">
		<a href={resolve('/teacher')}>Back to exercises</a>
		{#if exercise.visible_to_students}
			·
			<a href={resolve('/exercise/[id]', { id: exercise.id })}>Open as student</a>
		{/if}
	</p>

	<p class="prompt">{exercise.prompt}</p>

	<section class="solution-block">
		<h2>Solution</h2>
		<pre class="dfa-text">{solutionText}</pre>
	</section>

	{#if submissions.length === 0}
		<p class="muted">No submissions yet.</p>
	{:else}
		<ul class="submission-list">
			{#each submissions as sub (sub.id)}
				<li>
					<p class="meta">
						<span class="email">{sub.email}</span>
						{#if sub.role === 'teacher'}
							· <span class="badge-warn">Teacher account</span>
						{/if}
						·
						<span class="date">{new Date(sub.created_at).toLocaleString()}</span>
					</p>
					{#if sub.result_stale}
						<p class="notice" role="status">
							Auto-check result is stale. The solution changed since this attempt was graded.
						</p>
					{/if}
					{#if markOnOlderAttempt(sub)}
						<p class="notice" role="status">
							Mark on file is based on an older attempt than the one shown below.
						</p>
					{/if}
					<div class="result-wrap">
						<GradingResultView result={sub.result} error={null} audience="teacher" />
					</div>
					<pre class="dfa-text">{submissionText(sub)}</pre>
					{#if maxScore != null && markForms[sub.user_id] && sub.role !== 'teacher'}
						<form
							class="mark-form"
							onsubmit={(e) => {
								e.preventDefault();
								void saveMark(sub);
							}}
						>
							<label class="mark-field">
								<span>Score (0–{maxScore})</span>
								<input
									type="number"
									step="any"
									min="0"
									max={maxScore}
									required
									bind:value={markForms[sub.user_id].score}
									disabled={savingUserId === sub.user_id}
								/>
							</label>
							<label class="mark-field mark-field-grow">
								<span>Comment</span>
								<textarea
									rows="2"
									bind:value={markForms[sub.user_id].comment}
									disabled={savingUserId === sub.user_id}
								></textarea>
							</label>
							<button type="submit" disabled={savingUserId === sub.user_id}>
								{savingUserId === sub.user_id ? 'Saving…' : 'Save mark'}
							</button>
							{#if saveStatus[sub.user_id]}
								<span
									class={{
										'status-error': saveStatus[sub.user_id] !== 'Saved',
										'status-ok': saveStatus[sub.user_id] === 'Saved'
									}}
								>
									{saveStatus[sub.user_id]}
								</span>
							{/if}
							{#if marksByUserId[sub.user_id]}
								<span class="muted mark-saved">
									{#if markOnOlderAttempt(sub)}
										Mark on file (older attempt)
									{:else}
										Mark on file
									{/if}
								</span>
							{/if}
						</form>
					{:else if maxScore == null}
						<p class="muted mark-note">This exercise is not markable.</p>
					{/if}
				</li>
			{/each}
		</ul>
	{/if}
{/if}

<style>
	h1 {
		font-size: 20px;
		font-weight: 600;
		margin-bottom: 12px;
	}

	h2 {
		font-size: 14px;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--fg-muted);
		margin-bottom: 8px;
	}

	.muted {
		font-size: 14px;
		color: var(--fg-muted);
	}

	.toolbar {
		margin-bottom: 12px;
		font-size: 14px;
	}

	.prompt {
		font-size: 15px;
		color: var(--fg-muted);
		margin-bottom: 20px;
		line-height: 1.5;
	}

	.solution-block {
		margin-bottom: 28px;
	}

	.submission-list {
		list-style: none;
		display: flex;
		flex-direction: column;
		gap: 20px;
	}

	.meta {
		font-size: 14px;
		margin-bottom: 8px;
	}

	.email {
		font-weight: 500;
	}

	.date {
		font-size: 13px;
		color: var(--fg-muted);
	}

	.result-wrap {
		margin-bottom: 8px;
	}

	.dfa-text {
		margin: 0;
		padding: 12px;
		font-family: var(--mono);
		font-size: 13px;
		line-height: 1.5;
		background: var(--bg);
		border: 1px solid var(--border);
		border-radius: var(--radius);
		overflow-x: auto;
		white-space: pre;
	}

	.mark-note {
		margin-top: 12px;
		font-size: 13px;
	}

	.mark-form {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: 8px 12px;
		margin-top: 12px;
		padding-top: 12px;
		border-top: 1px solid var(--border);
		font-size: 13px;
	}

	.mark-field {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.mark-field-grow {
		flex: 1;
		min-width: 160px;
	}

	.mark-field span {
		font-size: 12px;
		color: var(--fg-muted);
	}

	.mark-field input {
		width: 5rem;
	}

	.mark-field textarea {
		resize: vertical;
		min-height: 2.5rem;
	}

	.mark-form button:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}

	.status-ok {
		font-size: 12px;
		color: var(--success);
		font-weight: 500;
	}

	.status-error {
		font-size: 12px;
		color: var(--error);
	}

	.mark-saved {
		font-size: 12px;
	}

	.notice {
		font-size: 13px;
		color: var(--fg-muted);
		background: var(--error-bg);
		border: 1px solid var(--border);
		border-radius: var(--radius);
		padding: 8px 10px;
		margin: 0 0 8px;
	}

	.badge-warn {
		font-size: 12px;
		color: var(--error);
		font-weight: 500;
	}
</style>
