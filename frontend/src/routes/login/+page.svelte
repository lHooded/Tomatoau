<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { requestCode, verifyCode } from '$lib/api';
	import { auth, safeRedirectPath } from '$lib/auth.svelte';

	type Step = 'email' | 'code';

	let step = $state<Step>('email');
	let email = $state('');
	let code = $state('');
	let isNew = $state(false);
	let consent = $state(false);
	let devCode = $state<string | undefined>(undefined);
	let error = $state('');
	let pending = $state(false);

	$effect(() => {
		if (auth.ready && auth.user) {
			void goto(safeRedirectPath(page.url.searchParams.get('redirect')));
		}
	});

	async function sendCode(e: Event) {
		e.preventDefault();
		error = '';
		pending = true;
		try {
			const result = await requestCode(email.trim());
			isNew = result.is_new;
			consent = false;
			devCode = result.dev_code ?? undefined;
			step = 'code';
		} catch (err) {
			error = err instanceof Error ? err.message : 'Failed to send code.';
		} finally {
			pending = false;
		}
	}

	async function submitCode(e: Event) {
		e.preventDefault();
		error = '';
		pending = true;
		try {
			const result = await verifyCode(email.trim(), code.trim(), isNew ? consent : false);
			auth.user = result.user;
			auth.ready = true;
			await goto(safeRedirectPath(page.url.searchParams.get('redirect')));
		} catch (err) {
			error = err instanceof Error ? err.message : 'Verification failed.';
		} finally {
			pending = false;
		}
	}

	function backToEmail() {
		step = 'email';
		code = '';
		isNew = false;
		consent = false;
		devCode = undefined;
		error = '';
	}
</script>

<svelte:head>
	<title>Sign in — Automata Tool</title>
	<meta name="description" content="Sign in with a one-time code sent to your email." />
</svelte:head>

<h1>Sign in</h1>
<p class="subtitle">Enter your email to receive a one-time code.</p>

{#if step === 'email'}
	<form class="stacked-form" onsubmit={sendCode}>
		<label>
			Email
			<input
				type="email"
				bind:value={email}
				required
				autocomplete="email"
				placeholder="you@example.com"
				disabled={pending}
			/>
		</label>
		{#if error}
			<p class="form-error" role="alert">{error}</p>
		{/if}
		<button type="submit" class="primary" disabled={pending || !email.trim()}>
			{pending ? 'Sending…' : 'Send code'}
		</button>
	</form>
{:else}
	<form class="stacked-form" onsubmit={submitCode}>
		<p class="sent-to">
			Code sent to <strong>{email}</strong>
			<button type="button" class="linkish" onclick={backToEmail}>Change</button>
		</p>

		{#if devCode}
			<p class="dev-code" role="status">
				Local development code (email not configured): <code>{devCode}</code>
			</p>
		{/if}

		<label>
			One-time code
			<input
				type="text"
				bind:value={code}
				required
				autocomplete="one-time-code"
				inputmode="numeric"
				placeholder="6-digit code"
				disabled={pending}
			/>
		</label>

		{#if isNew}
			<label class="consent">
				<input type="checkbox" bind:checked={consent} disabled={pending} />
				<span>
					I consent to storing my email, exercise submissions, and any teacher marks for teaching
					and research evaluation in this tool.
				</span>
			</label>
		{/if}

		{#if error}
			<p class="form-error" role="alert">{error}</p>
		{/if}

		<button type="submit" class="primary" disabled={pending || !code.trim() || (isNew && !consent)}>
			{pending ? 'Verifying…' : 'Sign in'}
		</button>
	</form>
{/if}

<style>
	h1 {
		font-size: 20px;
		font-weight: 600;
		margin-bottom: 8px;
	}

	.subtitle {
		font-size: 14px;
		color: var(--fg-muted);
		margin-bottom: 24px;
	}

	.stacked-form {
		max-width: 400px;
	}

	.consent {
		flex-direction: row;
		align-items: flex-start;
		gap: 10px;
		font-weight: 400;
		color: var(--fg-muted);
		line-height: 1.4;
	}

	.consent input[type='checkbox'] {
		margin-top: 3px;
		flex-shrink: 0;
	}

	.sent-to {
		font-size: 14px;
		color: var(--fg-muted);
	}

	.linkish {
		border: none;
		background: none;
		padding: 0;
		margin-left: 8px;
		color: var(--accent);
		font-size: inherit;
		text-decoration: underline;
	}

	.linkish:hover {
		border: none;
		color: var(--accent-hover);
	}

	.dev-code {
		font-size: 14px;
		padding: 10px 12px;
		background: var(--success-bg);
		color: var(--success);
		border: 1px solid var(--success);
		border-radius: var(--radius);
	}

	.dev-code code {
		font-weight: 600;
		letter-spacing: 0.05em;
	}
</style>
