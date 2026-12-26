# Notebook

Keep one writer and use Recreate. Overlapping pods can corrupt the JSONL.

With `NOTEBOOK_SENSITIVE_DEFAULT=exclude`, bare reads omit entries marked
`"exportable": false`. Callers can override this with `include_sensitive: true`.
Keep the endpoint private.
