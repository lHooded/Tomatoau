<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { auth } from '$lib/auth.svelte';

	let { children } = $props();

	$effect(() => {
		if (!auth.ready) return;
		if (!auth.user) {
			const redirect = encodeURIComponent(page.url.pathname + page.url.search);
			void goto(`${resolve('/login')}?redirect=${redirect}`);
			return;
		}
		if (auth.user.role !== 'teacher') {
			return;
		}
	});
</script>

<div class="teacher-wide">
	{#if !auth.ready}
		<p class="muted">Loading…</p>
	{:else if !auth.user}
		<p class="muted">Redirecting to sign in…</p>
	{:else if auth.user.role !== 'teacher'}
		<h1>Teachers only</h1>
		<p class="muted">
			This area is for teacher accounts.
			<a href={resolve('/')}>Back to exercises</a>
		</p>
	{:else}
		{@render children()}
	{/if}
</div>

<style>
	h1 {
		font-size: 20px;
		font-weight: 600;
		margin-bottom: 8px;
	}

	.muted {
		font-size: 14px;
		color: var(--fg-muted);
	}
</style>
