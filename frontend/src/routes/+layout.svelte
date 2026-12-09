<script lang="ts">
	import { afterNavigate, goto } from '$app/navigation';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import favicon from '$lib/assets/favicon.svg';
	import { auth } from '$lib/auth.svelte';
	import { fetchMe, logout } from '$lib/api';
	import '../global.css';

	let { children } = $props();

	let loggingOut = $state(false);
	let logoutError = $state('');

	afterNavigate(async () => {
		try {
			auth.user = await fetchMe();
		} catch {
			auth.user = null;
		} finally {
			auth.ready = true;
		}
	});

	function loginHref(): string {
		const path = page.url.pathname + page.url.search;
		if (path === '/login' || path.startsWith('/login?')) {
			return resolve('/login');
		}
		return `${resolve('/login')}?redirect=${encodeURIComponent(path)}`;
	}

	async function handleLogout() {
		loggingOut = true;
		logoutError = '';
		try {
			await logout();
			auth.user = null;
			if (page.url.pathname.startsWith('/teacher')) {
				await goto(resolve('/'));
			}
		} catch (err) {
			logoutError = err instanceof Error ? err.message : 'Sign out failed.';
		} finally {
			loggingOut = false;
		}
	}
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
	<title>Automata Tool</title>
	<meta
		name="description"
		content="An interactive teaching tool for learning about finite automata."
	/>
</svelte:head>

<header>
	<a href={resolve('/')} class="logo">Automata Tool</a>
	<nav>
		{#if auth.ready}
			{#if auth.user}
				{#if auth.user.role === 'teacher'}
					<a href={resolve('/teacher')}>Teacher</a>
				{/if}
				<span class="user-email">{auth.user.email}</span>
				<button type="button" class="nav-quiet" onclick={handleLogout} disabled={loggingOut}>
					{loggingOut ? 'Signing out…' : 'Sign out'}
				</button>
			{:else}
				<a href={loginHref()}>Sign in</a>
			{/if}
		{/if}
	</nav>
</header>

{#if logoutError}
	<p class="banner-error" role="alert">{logoutError}</p>
{/if}

<main>
	{@render children()}
</main>

<style>
	header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		border-bottom: 1px solid var(--border);
		padding: 12px 24px;
		background: var(--surface);
	}

	.logo {
		font-weight: 600;
		font-size: 15px;
		color: var(--fg);
		text-decoration: none;
	}

	.logo:hover {
		text-decoration: none;
	}

	nav {
		display: flex;
		align-items: center;
		gap: 12px;
		font-size: 14px;
	}

	.user-email {
		color: var(--fg-muted);
	}

	nav a {
		font-weight: 500;
	}

	.nav-quiet {
		background: transparent;
		border-color: transparent;
		color: var(--fg-muted);
		padding: 4px 8px;
	}

	.nav-quiet:hover {
		border-color: var(--border);
		color: var(--fg);
	}

	nav button:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}

	.banner-error {
		font-size: 13px;
		color: var(--error);
		background: var(--error-bg);
		padding: 8px 24px;
		margin: 0;
	}

	main {
		max-width: 720px;
		margin: 0 auto;
		padding: 32px 24px;
	}

	:global(body:has(.teacher-wide)) main {
		max-width: 960px;
	}

	:global(body:has(.workspace)) main {
		max-width: 1280px;
		padding-top: 20px;
	}
</style>
