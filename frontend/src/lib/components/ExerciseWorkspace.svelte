<script lang="ts">
	import { onMount } from 'svelte';
	import { resolve } from '$app/paths';
	import { fetchMyLatestSubmission, submitForGrading } from '$lib/api';
	import type { Exercise, GradingResult, MySubmission } from '$lib/api';
	import { auth } from '$lib/auth.svelte';
	import { readDraft, writeDraft } from '$lib/drafts';
	import ModelEditor from '$lib/components/ModelEditor.svelte';
	import ModelRender from '$lib/components/ModelRender.svelte';
	import TestRunner from '$lib/components/TestRunner.svelte';
	import GradingResultView from '$lib/components/GradingResult.svelte';
	import { getModel, type RunStep } from '$lib/models';

	interface Props {
		exercise: Exercise;
	}

	let { exercise }: Props = $props();

	const model = $derived(getModel(exercise.exercise_type));

	let editorText = $state('');
	const editorResult = $derived(model ? model.parse(editorText) : { object: null, errors: [] });
	const currentObject = $derived(editorResult.object);
	const diagramObject = $derived(editorResult.diagram ?? null);

	let gradingResult: GradingResult | null = $state(null);
	let gradingError: string | null = $state(null);
	let restoreError: string | null = $state(null);
	let submitting = $state(false);
	/** Test run step highlighted on diagram. */
	let highlight: RunStep | null = $state.raw(null);

	/**
	 * True after the editor has been populated from the draft/server (used to gate
	 * autosave)
	 */
	let ready = $state(false);
	let loadedText: string | null = $state(null);
	let latestServer: MySubmission | null = $state(null);
	/** Undo text for "Restore last submission". Only stored in memory. */
	let undoText: string | null = $state(null);

	const signedIn = $derived(auth.user !== null);
	const userId = $derived(auth.user?.id ?? null);

	onMount(() => {
		let cancelled = false;

		(async () => {
			try {
				while (!auth.ready && !cancelled) {
					await new Promise((r) => setTimeout(r, 30));
				}
				if (cancelled || !model) return;

				const uid = auth.user?.id ?? null;
				const draft = readDraft(exercise.id, uid);
				const usableDraft = draft && draft.text !== '' ? draft : null;

				let latest: MySubmission | null = null;
				if (auth.user) {
					try {
						latest = await fetchMyLatestSubmission(exercise.id);
					} catch {
						if (!cancelled) restoreError = "Couldn't load your saved work.";
					}
				}
				if (cancelled) return;

				if (latest) {
					latestServer = latest;
					gradingResult = latest.result;
				}

				// Don't clobber any text typed while we were loading.
				if (editorText === '') {
					if (usableDraft && latest) {
						const serverTs = Date.parse(latest.created_at);
						editorText =
							Number.isFinite(serverTs) && usableDraft.updatedAt >= serverTs
								? usableDraft.text
								: model.serialize(latest.submission);
					} else if (usableDraft) {
						editorText = usableDraft.text;
					} else if (latest) {
						editorText = model.serialize(latest.submission);
					}
				}
			} finally {
				if (!cancelled) {
					loadedText = editorText;
					ready = true;
				}
			}
		})();

		return () => {
			cancelled = true;
		};
	});

	// Only autosave after the student edits away from what we loaded in.
	$effect(() => {
		if (!ready || loadedText === null) return;
		const text = editorText;
		const asLoaded = loadedText;
		if (text === asLoaded) return;

		const id = exercise.id;
		const uid = userId;
		const timer = setTimeout(() => writeDraft(id, uid, text), 350);
		return () => clearTimeout(timer);
	});

	function restoreLastSubmission() {
		if (!latestServer || !model) return;
		undoText = editorText;
		editorText = model.serialize(latestServer.submission);
		loadedText = editorText;
		gradingResult = latestServer.result;
	}

	function undoRestore() {
		if (undoText === null) return;
		editorText = undoText;
		undoText = null;
		// We should keep loadedText as the restored submission so that this "undo" operation
		// is counted as an edit and is written to the browser draft.
	}

	async function handleSubmit() {
		gradingResult = null;
		gradingError = null;

		if (!model || !currentObject) {
			gradingError = signedIn
				? `Fix the ${model?.label ?? 'definition'} errors above before saving.`
				: `Fix the ${model?.label ?? 'definition'} errors above before checking.`;
			return;
		}

		submitting = true;
		try {
			gradingResult = await submitForGrading(exercise.id, currentObject);
			let draftAt = Date.now();
			if (signedIn) {
				try {
					latestServer = await fetchMyLatestSubmission(exercise.id);
					const serverTs = latestServer ? Date.parse(latestServer.created_at) : NaN;
					if (Number.isFinite(serverTs)) draftAt = serverTs;
				} catch {
					// If the refresh fails, leave the current restore target as it is.
				}
			}
			writeDraft(exercise.id, userId, editorText, draftAt);
			loadedText = editorText;
		} catch (err) {
			gradingError = err instanceof Error ? err.message : String(err);
		} finally {
			submitting = false;
		}
	}
</script>

{#if !model}
	<p class="restore-notice" role="alert">
		Unsupported exercise type “{exercise.exercise_type}”.
	</p>
{:else}
	<div class="workspace">
		<div class="column">
			<section>
				<h2>{model.label} definition</h2>
				{#if restoreError}
					<p class="restore-notice" role="status">{restoreError}</p>
				{/if}
				{#if !signedIn}
					<p class="guest-note">
						Checking works without an account; your browser keeps a local draft.
						<a
							href={`${resolve('/login')}?redirect=${encodeURIComponent(resolve('/exercise/[id]', { id: exercise.id }))}`}
							>Sign in</a
						>
						to save submissions.
					</p>
				{/if}
				{#if signedIn && latestServer}
					<p class="restore-actions">
						<button type="button" class="linkish" onclick={restoreLastSubmission}>
							Restore last submission
						</button>
						{#if undoText !== null}
							<button type="button" class="linkish" onclick={undoRestore}>Undo restore</button>
						{/if}
					</p>
				{/if}
				<ModelEditor {model} bind:text={editorText} />
			</section>

			<section>
				<div class="check-row">
					<button
						id="submit-grading"
						class="primary"
						onclick={handleSubmit}
						disabled={submitting || !currentObject}
					>
						{#if submitting}
							{signedIn ? 'Saving…' : 'Checking…'}
						{:else}
							{signedIn ? 'Save & check' : 'Check'}
						{/if}
					</button>
				</div>
				<div class="grading-result-area" aria-live="polite">
					<GradingResultView result={gradingResult} error={gradingError} />
				</div>
			</section>
		</div>

		<div class="column side">
			{#if model.toDiagram}
				<section>
					<h2>Diagram</h2>
					<ModelRender {model} object={diagramObject} {highlight} />
				</section>
			{/if}

			{#if model.testString}
				<section>
					<h2>Test</h2>
					<TestRunner {model} object={diagramObject} onhighlight={(step) => (highlight = step)} />
				</section>
			{/if}
		</div>
	</div>
{/if}

<style>
	h2 {
		font-size: 14px;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--fg-muted);
		margin-bottom: 8px;
	}

	section {
		display: flex;
		flex-direction: column;
	}

	.workspace {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 20px;
	}

	.column {
		display: flex;
		flex-direction: column;
		gap: 16px;
		min-width: 0;
	}

	/*
	 * Laptops and up: definition on the left, diagram and tester to the right so that
	 * everything can be seen without scrolling.
	 */
	@media (min-width: 960px) {
		.workspace {
			grid-template-columns: minmax(0, 5fr) minmax(0, 6fr);
			align-items: start;
		}

		.side {
			position: sticky;
			top: 16px;
		}
	}

	.check-row {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.guest-note,
	.restore-notice,
	.restore-actions {
		font-size: 13px;
		color: var(--fg-muted);
		margin: 0 0 8px;
	}

	.restore-actions {
		display: flex;
		flex-wrap: wrap;
		gap: 12px;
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

	.grading-result-area:not(:empty) {
		margin-top: 10px;
	}
</style>
