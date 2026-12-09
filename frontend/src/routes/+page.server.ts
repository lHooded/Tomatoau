import { error } from '@sveltejs/kit';
import { env } from '$env/dynamic/private';
import { fetchExercises } from '$lib/api';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch }) => {
	try {
		const exercises = await fetchExercises(fetch, env.BACKEND_URL);
		return { exercises };
	} catch {
		error(500, 'Failed to load exercises. Is the backend running?');
	}
};
