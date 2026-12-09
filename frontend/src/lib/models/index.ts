import type { ModelDef } from './types';
import { dfaModel } from './dfa';
import { nfaModel } from './nfa';
import { stubModel } from './stub';

// Frontend half of the registry of exercise types. For each of these, there must be a
// grader of the same name in backend/src/grading/__init__.py (this is checked by a
// backend test) To add an exercise type, implement a module satisfying the ModelDef
// interface, and register it in this file.
export const MODELS: Record<string, ModelDef> = {
	dfa: dfaModel,
	nfa: nfaModel,
	stub: stubModel
};

export function getModel(exerciseType: string): ModelDef | null {
	return MODELS[exerciseType] ?? null;
}

/** Types shown in the teacher create picker for the given app_env. */
export function pickerModels(appEnv: string): ModelDef[] {
	return Object.values(MODELS).filter(
		(m) =>
			m.teacherPicker === 'always' ||
			(m.teacherPicker === 'development' && appEnv === 'development')
	);
}

export type { ModelDef, ModelParseResult, RunStep, StringTestResult } from './types';
