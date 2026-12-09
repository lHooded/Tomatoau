<script lang="ts">
	import type { GradingResult } from '$lib/api';

	interface Props {
		result: GradingResult | null;
		error: string | null;
		/** Different wording for success / fallbacks for student and teacher. */
		audience?: 'student' | 'teacher';
	}

	let { result, error, audience = 'student' }: Props = $props();
</script>

{#if error}
	<div class="grading-feedback grading-error" role="alert">
		<p>{error}</p>
	</div>
{:else if result}
	<div class="grading-feedback" class:grading-success={result.equivalent} role="status">
		{#if result.equivalent}
			<p class="grading-message">
				{audience === 'teacher' ? 'Equivalent to the solution.' : 'Your submission is correct.'}
			</p>
		{:else if result.feedback}
			<p class="grading-message">{result.feedback}</p>
		{:else if result.counterexample !== null}
			<p class="grading-message">
				{#if audience === 'teacher'}
					Counterexample
				{:else}
					Consider the string
				{/if}
				{#if result.counterexample === ''}
					<code>ε</code>
					{#if audience === 'student'}
						(the empty string).
					{/if}
				{:else}
					<code>"{result.counterexample}"</code>{audience === 'student' ? '.' : ''}
				{/if}
			</p>
		{:else}
			<p class="grading-message">
				{audience === 'teacher'
					? 'Not equivalent to the solution.'
					: 'Your submission is not equivalent to the expected solution.'}
			</p>
		{/if}
		{#if result.grade !== null}
			<p class="grading-message grading-score">
				Partial grade: {(result.grade * 100).toFixed(2)}%
			</p>
		{/if}
	</div>
{/if}

<style>
	.grading-feedback {
		font-size: 14px;
		padding: 10px 14px;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
	}

	.grading-success {
		border-color: var(--success);
		background: var(--success-bg);
	}

	.grading-error {
		color: var(--error);
		background: var(--error-bg);
		border-color: var(--error);
	}

	.grading-message {
		line-height: 1.5;
	}

	.grading-score {
		margin-top: 8px;
		font-weight: 600;
	}

	code {
		font-family: var(--mono);
		font-size: 13px;
		background: var(--bg);
		padding: 1px 5px;
		border-radius: 3px;
		border: 1px solid var(--border);
	}
</style>
