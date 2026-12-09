import { browser } from '$app/environment';

export type ExerciseDraft = {
	text: string;
	updatedAt: number;
};

function draftStorageKey(exerciseId: string, userId: string | null): string {
	return `exercise-draft:${exerciseId}:${userId ?? 'guest'}`;
}

/** Read a local draft or null if it doesn't exist or is corrupted or unavailable. */
export function readDraft(exerciseId: string, userId: string | null): ExerciseDraft | null {
	if (!browser) return null;
	try {
		const raw = localStorage.getItem(draftStorageKey(exerciseId, userId));
		if (!raw) return null;
		const parsed: unknown = JSON.parse(raw);
		if (typeof parsed !== 'object' || parsed === null) return null;
		const text = (parsed as { text?: unknown }).text;
		const updatedAt = (parsed as { updatedAt?: unknown }).updatedAt;
		if (typeof text !== 'string' || typeof updatedAt !== 'number' || !Number.isFinite(updatedAt)) {
			return null;
		}
		return { text, updatedAt };
	} catch {
		return null;
	}
}

/** Persist a draft to local storage */
export function writeDraft(
	exerciseId: string,
	userId: string | null,
	text: string,
	updatedAt: number = Date.now()
): void {
	if (!browser) return;
	try {
		const draft: ExerciseDraft = { text, updatedAt };
		localStorage.setItem(draftStorageKey(exerciseId, userId), JSON.stringify(draft));
	} catch {
		// Ignore if we failed to save the draft.
	}
}
