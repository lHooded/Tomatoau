import type { AuthUser } from '$lib/api';

/** Shared session state (updated by root layout) */
export const auth = $state({
	user: null as AuthUser | null,
	ready: false
});

export function isSignedIn(): boolean {
	return auth.user !== null;
}

export function isTeacher(): boolean {
	return auth.user?.role === 'teacher';
}

/** The safe redirect path from a query param (always a relative URL in the app) */
export function safeRedirectPath(raw: string | null | undefined, fallback = '/'): string {
	if (!raw) return fallback;
	if (!raw.startsWith('/') || raw.startsWith('//')) return fallback;
	return raw;
}
