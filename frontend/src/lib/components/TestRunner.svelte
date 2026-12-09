<script lang="ts">
	import type { ModelDef, RunStep } from '$lib/models';

	interface Props {
		model: ModelDef;
		/** Diagram/live-test payload (possibly incomplete). null if not usable. */
		object: Record<string, unknown> | null;
		inputId?: string;
		/** Called with the step to highlight on the diagram, or null to clear it. */
		onhighlight?: (step: RunStep | null) => void;
	}

	let { model, object, inputId = 'test-input', onhighlight }: Props = $props();

	const STEP_MS = 700;

	let input = $state('');
	let error: string | null = $state(null);
	interface Run {
		input: string;
		accepted: boolean;
		trace?: string;
		steps: RunStep[];
		/**
		 * This is the object that the run was performed on, the run becomes stale when this
		 * changes.
		 */
		object: Record<string, unknown>;
	}

	let run = $state.raw<Run | null>(null);
	let stepIndex = $state(0);
	let playing = $state(false);

	const stale = $derived(run !== null && run.object !== object);
	const lastStep = $derived(run ? run.steps.length - 1 : 0);
	const done = $derived(stepIndex >= lastStep);

	function prefersReducedMotion(): boolean {
		return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
	}

	function start() {
		error = null;
		run = null;
		playing = false;
		onhighlight?.(null);

		if (!model.testString) {
			error = 'This model type has no string tester.';
			return;
		}
		if (!object) {
			error = 'Add a start state to test strings.';
			return;
		}
		const result = model.testString(object, input);
		if (result.error) {
			error = result.error;
			return;
		}
		run = {
			input,
			accepted: result.accepted,
			trace: result.trace,
			steps: result.steps ?? [],
			object
		};
		if (run.steps.length === 0) return;
		if (prefersReducedMotion()) {
			stepIndex = run.steps.length - 1;
		} else {
			stepIndex = 0;
			playing = run.steps.length > 1;
		}
	}

	function go(index: number) {
		playing = false;
		stepIndex = Math.max(0, Math.min(lastStep, index));
	}

	function togglePlay() {
		if (done) stepIndex = 0;
		playing = !playing;
	}

	// Advance when playing.
	$effect(() => {
		if (!playing) return;
		if (done) {
			playing = false;
			return;
		}
		const timer = setTimeout(() => (stepIndex += 1), STEP_MS);
		return () => clearTimeout(timer);
	});

	// Highlight the diagram as we go through the run. If the definition of the automata
	// changes, clear the highlight.
	$effect(() => {
		if (!run || stale || run.steps.length === 0) {
			onhighlight?.(null);
			return;
		}
		onhighlight?.(run.steps[stepIndex]);
	});

	$effect(() => {
		if (stale) playing = false;
	});

	function handleKeydown(e: KeyboardEvent) {
		if (e.key === 'Enter') {
			e.preventDefault();
			start();
		}
	}
</script>

{#if model.testString}
	<div class="test-runner">
		<div class="input-row">
			<label for={inputId}>Test string</label>
			<div class="field">
				<input
					id={inputId}
					type="text"
					bind:value={input}
					onkeydown={handleKeydown}
					placeholder="e.g. abba (empty = ε)"
					spellcheck="false"
					autocomplete="off"
					style="font-family: var(--mono);"
				/>
				<button type="button" onclick={start}>Run</button>
			</div>
		</div>

		{#if error}
			<p class="error">{error}</p>
		{/if}

		{#if run}
			<div
				class="result"
				class:accepted={run.accepted}
				class:rejected={!run.accepted}
				class:stale
				aria-live="polite"
			>
				<span class="verdict">
					{run.accepted ? 'Accepted' : 'Rejected'}
					{#if stale}<span class="stale-note">(definition changed since this run)</span>{/if}
				</span>
				{#if run.trace}
					<code class="trace">{run.trace}</code>
				{/if}
			</div>

			{#if run.steps.length > 1 && !stale}
				<div class="player">
					<div class="tape" aria-label="Input read so far">
						{#each [...run.input] as ch, i (i)}
							<span class:read={i < stepIndex} class:current={i === stepIndex - 1}>{ch}</span>
						{/each}
					</div>
					<div class="controls">
						<button type="button" onclick={() => go(0)} disabled={stepIndex === 0}>⏮ Start</button>
						<button type="button" onclick={() => go(stepIndex - 1)} disabled={stepIndex === 0}
							>◀ Back</button
						>
						<button type="button" onclick={togglePlay}>{playing ? '❚❚ Pause' : '▶ Play'}</button>
						<button type="button" onclick={() => go(stepIndex + 1)} disabled={done}>Step ▶</button>
						<span class="counter">{stepIndex} / {lastStep}</span>
					</div>
				</div>
			{/if}
		{/if}
	</div>
{/if}

<style>
	.test-runner {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.input-row {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	label {
		font-size: 13px;
		font-weight: 500;
		color: var(--fg-muted);
	}

	.field {
		display: flex;
		gap: 6px;
	}

	.field input {
		flex: 1;
		font-size: 14px;
	}

	.error {
		font-size: 13px;
		color: var(--error);
	}

	.result {
		font-size: 13px;
		padding: 8px 12px;
		border-radius: var(--radius);
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.result.accepted {
		background: var(--success-bg);
		color: var(--success);
	}

	.result.rejected {
		background: var(--error-bg);
		color: var(--error);
	}

	.result.stale {
		opacity: 0.6;
	}

	.verdict {
		font-weight: 600;
	}

	.stale-note {
		font-weight: 400;
		color: var(--fg-muted);
	}

	.trace {
		font-size: 13px;
		color: var(--fg);
		word-break: break-all;
	}

	.player {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.tape {
		display: flex;
		flex-wrap: wrap;
		gap: 2px;
		font-family: var(--mono);
		font-size: 14px;
	}

	.tape span {
		min-width: 1.4em;
		text-align: center;
		border: 1px solid var(--border);
		border-radius: 3px;
		background: var(--surface);
		color: var(--fg-muted);
	}

	.tape span.read {
		color: var(--fg);
		background: var(--bg);
	}

	.tape span.current {
		border-color: var(--highlight-stroke);
		background: var(--highlight-fill);
		color: var(--fg);
	}

	.controls {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px;
	}

	.controls button {
		font-size: 13px;
		padding: 3px 10px;
	}

	.counter {
		font-size: 12px;
		color: var(--fg-muted);
		font-variant-numeric: tabular-nums;
	}
</style>
