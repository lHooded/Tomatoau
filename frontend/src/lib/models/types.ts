/**
 * This is the frontend definition for the exercise type (aka "model", e.g., a DFA). The
 * frontend is in charge of the text editor: parsing user input into JSON that the API
 * expects, and serializing JSON back into editor text. Validation and grading are done
 * on the backend.
 */

export interface ModelParseResult {
	/** The parsed submission that is ready to be sent to the API (null on error). */
	object: Record<string, unknown> | null;
	errors: string[];
	/** Live sketch for a model, may be in-progress. */
	diagram?: Record<string, unknown> | null;
}

export interface StringTestResult {
	accepted: boolean;
	trace?: string;
	error?: string;
	/**
	 * For animating the path on the diagram, one entry per input symbol consumed (plus the
	 * start). Optional.
	 */
	steps?: RunStep[];
}

/**
 * The states occupied after one step and the (from, to) diagram edges traversed to get
 * there.
 */
export interface RunStep {
	states: string[];
	edges: [string, string][];
}

export interface ModelDef {
	id: string;
	label: string;
	/**
	 * Whether this type should be shown in the teacher's create-exercise picker: -
	 * 'always' - 'development' for types that aren't ready for real use yet.
	 */
	teacherPicker: 'always' | 'development';
	parse: (text: string) => ModelParseResult;
	serialize: (obj: Record<string, unknown>) => string;
	/** Runs the model on one input locally, for example to trace through a DFA. Optional. */
	testString?: (obj: Record<string, unknown>, input: string) => StringTestResult;
	/** A function that renders an object to Graphviz DOT format. Optional. */
	toDiagram?: (obj: Record<string, unknown>) => string;
	/**
	 * A valid submission of the editor contents. Used as a prefill in the teacher's create
	 * form, and (via serialize) as the placeholder text for the empty editor for students.
	 */
	example: Record<string, unknown>;
}
