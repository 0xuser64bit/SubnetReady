# ADR-0012: Run the Python engine in the browser

**Status:** Accepted (2026-12-24)

## Context

ADR-0009 accepted a small TypeScript copy of the rule evaluator. With real parsing and
type tracking, a copy would be a second implementation that drifts.

## Decision

Run the packaged Python in Pyodide inside a web worker. Host Pyodide with the site and
commit the engine bundle, checked by `make check`. Set a content security policy that
allows requests to the site's own origin only.

## Consequences

- The page and the CLI give the same answer by construction.
- The first check downloads a few megabytes of Python runtime. Precomputed examples keep
  the page useful until then, and the runtime is cached.
