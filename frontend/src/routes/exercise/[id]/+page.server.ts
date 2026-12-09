import { error } from '@sveltejs/kit';
import { env } from '$env/dynamic/private';
import { fetchExercise } from '$lib/api';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, fetch }) => {
	try {
		const exercise = await fetchExercise(params.id, fetch, env.BACKEND_URL);
		return { exercise };
	} catch (err) {
		const message = err instanceof Error ? err.message : String(err);
		if (message.includes('not found')) {
			error(404, message);
		}
		error(500, 'Failed to load exercise. Is the backend running?');
	}
};
