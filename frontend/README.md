# Frontend

SvelteKit frontend used by teachers and students.

This README documents the layout of this app and some conventions. For how to install
and run the app, see the repository [README](../README.md).

## Layout

| Path                       | Purpose                                                               |
| -------------------------- | --------------------------------------------------------------------- |
| `src/routes/`              | Pages: exercise list, exercise workspace, sign-in, teacher dashboard  |
| `src/lib/models/`          | One editor module per exercise type (parse, serialize, local testing) |
| `src/lib/fa.ts`            | The plain-text DFA/NFA format, parser errors and in-browser simulator |
| `src/lib/fa-dot.ts`        | Graphviz DOT for the live diagram                                     |
| `src/lib/api.ts`           | Typed fetch helpers for the backend API                               |
| `src/lib/api.generated.ts` | API types generated from the backend's OpenAPI schema                 |
| `src/lib/components/`      | Shared components (editor, diagram, animated test runner, feedback)   |
| `tests/`                   | Parser/simulator tests (`npm test`, Node's built-in runner)           |

## API types

`api.generated.ts` is auto-generated. After changing the response model on the backend,
regenerate (requires `uv` and the backend checked out in a directory next to it):

```bash
npm run gen:api
```

## Development

```bash
npm install
npm run dev      # dev server on :5173
npm run check    # svelte-check (types)
npm test         # parser and simulator tests
npm run lint     # prettier + eslint
npm run format   # prettier --write
```
