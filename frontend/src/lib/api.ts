/**
 * Typed fetch helpers for the backend API. The types in api.generated.ts are generated
 * from the backend's OpenAPI schema (`npm run gen:api`); these aliases point to the
 * relevant backend response types without having to be kept up to date by hand.
 */

import { browser } from '$app/environment';
import { env as publicEnv } from '$env/dynamic/public';
import type { components } from './api.generated';

export type { components };

type Schemas = components['schemas'];

export type Exercise = Schemas['PublicExercise'];
export type GradingResult = Schemas['GradeResponse'];
export type AuthUser = Schemas['PublicUser'];
export type AppMeta = Schemas['MetaResponse'];
export type MySubmission = Schemas['MySubmissionResponse'];
export type TeacherExerciseListItem = Schemas['TeacherExerciseListItem'];
export type TeacherExerciseDetail = Schemas['TeacherExerciseDetail'];
export type TeacherExercise = TeacherExerciseDetail | TeacherExerciseListItem;
export type TeacherMark = Schemas['TeacherMarkResponse'];

export type ModelSubmission = Record<string, unknown>;

export type TeacherSubmission = Omit<Schemas['TeacherSubmissionRow'], 'result' | 'submission'> & {
	result: GradingResult;
	submission: ModelSubmission;
};

/**
 * The browser always uses the public URL to the backend. During server-side rendering
 * you can pass in the Docker-internal hostname, because the container cannot access the
 * browser-facing one.
 */
export function getBackendUrl(privateBackendUrl?: string): string {
	const publicUrl = publicEnv.PUBLIC_BACKEND_URL ?? 'http://localhost:8000';
	if (browser) {
		return publicUrl;
	}
	return privateBackendUrl || publicUrl;
}

async function readErrorDetail(res: Response): Promise<string> {
	const body = await res.json().catch(() => null);
	const detail = body?.detail;
	if (typeof detail === 'string') return detail;
	if (Array.isArray(detail)) return detail.map((d) => d.msg ?? JSON.stringify(d)).join('; ');
	return `${res.status} ${res.statusText}`;
}

export async function fetchMeta(fetcher: typeof fetch = fetch): Promise<AppMeta> {
	const res = await fetcher(`${getBackendUrl()}/meta`);
	if (!res.ok) {
		throw new Error(`Failed to fetch meta: ${await readErrorDetail(res)}`);
	}
	return res.json();
}

export async function fetchExercises(
	fetcher: typeof fetch = fetch,
	privateBackendUrl?: string
): Promise<Exercise[]> {
	const res = await fetcher(`${getBackendUrl(privateBackendUrl)}/exercises`);
	if (!res.ok) {
		throw new Error(`Failed to fetch exercises: ${await readErrorDetail(res)}`);
	}
	return res.json();
}

export async function fetchExercise(
	id: string,
	fetcher: typeof fetch = fetch,
	privateBackendUrl?: string
): Promise<Exercise> {
	const res = await fetcher(
		`${getBackendUrl(privateBackendUrl)}/exercises/${encodeURIComponent(id)}`
	);
	if (!res.ok) {
		throw new Error(
			res.status === 404
				? `Exercise '${id}' not found.`
				: `Failed to fetch exercise: ${await readErrorDetail(res)}`
		);
	}
	return res.json();
}

export async function submitForGrading(
	exerciseId: string,
	submission: ModelSubmission
): Promise<GradingResult> {
	const res = await fetch(`${getBackendUrl()}/grade`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		credentials: 'include',
		body: JSON.stringify({ exercise_id: exerciseId, submission })
	});
	if (!res.ok) {
		throw new Error(`Grading failed: ${await readErrorDetail(res)}`);
	}
	return res.json();
}

export async function fetchMyLatestSubmission(exerciseId: string): Promise<MySubmission | null> {
	const res = await fetch(
		`${getBackendUrl()}/submissions/me/latest?exercise_id=${encodeURIComponent(exerciseId)}`,
		{ credentials: 'include' }
	);
	// Both signed out (401) and no saved work (404) result in no work being restored.
	if (res.status === 401 || res.status === 404) return null;
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
	return res.json();
}

export async function fetchMe(): Promise<AuthUser | null> {
	const res = await fetch(`${getBackendUrl()}/auth/me`, { credentials: 'include' });
	if (res.status === 401) return null;
	if (!res.ok) {
		throw new Error(`Failed to fetch session: ${await readErrorDetail(res)}`);
	}
	return res.json();
}

export async function requestCode(email: string): Promise<Schemas['RequestCodeResponse']> {
	const res = await fetch(`${getBackendUrl()}/auth/request-code`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		credentials: 'include',
		body: JSON.stringify({ email })
	});
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
	return res.json();
}

export async function verifyCode(
	email: string,
	code: string,
	consent: boolean
): Promise<Schemas['VerifyResponse']> {
	const res = await fetch(`${getBackendUrl()}/auth/verify`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		credentials: 'include',
		body: JSON.stringify({ email, code, consent })
	});
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
	return res.json();
}

export async function logout(): Promise<void> {
	const res = await fetch(`${getBackendUrl()}/auth/logout`, {
		method: 'POST',
		credentials: 'include'
	});
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
}

export async function fetchTeacherExercises(): Promise<TeacherExerciseListItem[]> {
	const res = await fetch(`${getBackendUrl()}/teacher/exercises`, {
		credentials: 'include'
	});
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
	return res.json();
}

export async function fetchTeacherExercise(id: string): Promise<TeacherExerciseDetail> {
	const res = await fetch(`${getBackendUrl()}/teacher/exercises/${encodeURIComponent(id)}`, {
		credentials: 'include'
	});
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
	return res.json();
}

export async function createTeacherExercise(body: {
	id: string;
	title: string;
	prompt: string;
	solution: ModelSubmission;
	exercise_type?: string;
	visible_to_students?: boolean;
	max_score?: number | null;
}): Promise<TeacherExerciseDetail> {
	const res = await fetch(`${getBackendUrl()}/teacher/exercises`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		credentials: 'include',
		body: JSON.stringify(body)
	});
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
	return res.json();
}

export async function patchTeacherExercise(
	id: string,
	body: {
		title?: string;
		prompt?: string;
		solution?: ModelSubmission;
		visible_to_students?: boolean;
		max_score?: number | null;
	}
): Promise<TeacherExerciseDetail> {
	const res = await fetch(`${getBackendUrl()}/teacher/exercises/${encodeURIComponent(id)}`, {
		method: 'PATCH',
		headers: { 'Content-Type': 'application/json' },
		credentials: 'include',
		body: JSON.stringify(body)
	});
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
	return res.json();
}

export async function fetchTeacherSubmissions(exerciseId: string): Promise<TeacherSubmission[]> {
	const res = await fetch(
		`${getBackendUrl()}/teacher/exercises/${encodeURIComponent(exerciseId)}/submissions`,
		{ credentials: 'include' }
	);
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
	return res.json();
}

export async function fetchTeacherMarks(exerciseId: string): Promise<TeacherMark[]> {
	const res = await fetch(
		`${getBackendUrl()}/teacher/exercises/${encodeURIComponent(exerciseId)}/marks`,
		{ credentials: 'include' }
	);
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
	return res.json();
}

export async function upsertTeacherMark(
	exerciseId: string,
	studentUserId: string,
	body: { score: number; comment?: string | null; based_on_submission_id: string }
): Promise<TeacherMark> {
	const res = await fetch(
		`${getBackendUrl()}/teacher/exercises/${encodeURIComponent(exerciseId)}/marks/${encodeURIComponent(studentUserId)}`,
		{
			method: 'PUT',
			headers: { 'Content-Type': 'application/json' },
			credentials: 'include',
			body: JSON.stringify(body)
		}
	);
	if (!res.ok) {
		throw new Error(await readErrorDetail(res));
	}
	return res.json();
}
