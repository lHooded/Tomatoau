<script lang="ts">
	import type { ModelDef } from '$lib/models';

	interface Props {
		model: ModelDef;
		text?: string;
		inputId?: string;
	}

	let { model, text = $bindable(''), inputId = 'model-input' }: Props = $props();

	const result = $derived(model.parse(text));
	const placeholder = $derived(model.serialize(model.example));
</script>

<div class="editor">
	<label for={inputId} class="sr-only">{model.label} definition</label>
	<textarea
		id={inputId}
		bind:value={text}
		spellcheck="false"
		autocomplete="off"
		autocapitalize="off"
		{placeholder}
		rows="14"
	></textarea>

	{#if text.trim() !== '' && result.errors.length > 0}
		<ul class="errors">
			{#each result.errors as err (err)}
				<li>{err}</li>
			{/each}
		</ul>
	{/if}
</div>

<style>
	.editor {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	textarea {
		font-family: var(--mono);
		font-size: 14px;
		line-height: 1.6;
		resize: vertical;
		min-height: 180px;
		tab-size: 4;
		padding: 12px;
	}

	.errors {
		list-style: none;
		font-size: 13px;
		color: var(--error);
		background: var(--error-bg);
		border-radius: var(--radius);
		padding: 8px 12px;
		display: flex;
		flex-direction: column;
		gap: 2px;
	}
</style>
