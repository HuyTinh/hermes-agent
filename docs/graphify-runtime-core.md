# Runtime-core Graphify workflow

The default graph is scoped to the Hermes Python runtime and regenerated without
community clustering:

```bash
rtk graphify update . --no-cluster
```

Why:

- Graphify's JavaScript/TypeScript extractors bypass the AST cache. The default
  graph excludes large UI, website, test, skill, plugin, and bridge subtrees in
  `.graphifyignore`.
- `--no-cluster` also skips `graph.html`, whose 5,000-node visualization cap is
  inappropriate for this repository.
- The resulting runtime-core graph remains usable for `graphify query`,
  `graphify path`, and `graphify explain` while avoiding an expensive full
  community rebuild after ordinary Python-runtime edits.

Measured on 2026-07-28:

- prior full clustered update: 285 seconds, 169,389 nodes;
- cold runtime-core update: 44 seconds, 21,784 nodes;
- cached runtime-core update: 44 seconds, 21,680 nodes.

The last full clustered graph is preserved at
`graphify-out-full-backup-20260728/`. It is generated, untracked data and can
be restored by replacing `graphify-out/` with that directory. For a one-off
broad architecture review, use a separate output directory rather than
replacing the runtime-core graph:

```bash
GRAPHIFY_OUT=graphify-out-broad rtk graphify update .
```
