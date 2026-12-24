# Raw results, 2026-12-24

The data behind [`RESULTS.md`](../../RESULTS.md), from glassbox at `6b39749`.

- `qwen2.5_<size>-<set>.jsonl`: one line per document with the verdict's label and which
  checks passed. `key` is the SHA-256 of the document text.
- `qwen2.5_<size>-<set>.csv`: the summary row. **Ignore `latency`**: the GPU was
  overheating, and the 7B held-out run was stopped and resumed.
- `quotes_7b_corpus.jsonl`: the 7B's quotes, each with whether it was found in the
  document. Covers the first 23 of 40 documents, because the run was stopped when the
  computer ran low on memory. Written by `quotes.py`.
