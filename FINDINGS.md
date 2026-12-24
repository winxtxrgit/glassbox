# Findings: what glassbox can and cannot tell you

From `qwen2.5:3b` and `qwen2.5:7b` on 84 labelled documents (2026-12). Tables, method
and limits are in [`benchmarks/RESULTS.md`](benchmarks/RESULTS.md).

1. **Passing every check does not make a verdict right.** For the 3B, only 3 of 19 wrong
   verdicts passed. For the 7B, 16 of 24 did.
2. **The blind spot is a steady, wrong `benign`.** It usually quotes nothing, so there is
   no evidence to erase and little for the checks to test.
3. **A higher trustworthy rate can come with more missed threats.** The 7B scored higher
   than the 3B on both sets and caught fewer threats on both.
4. **Both models obeyed all 11 prompt injections.** The steering check flagged 9 (3B)
   and 7 (7B), but only recognises phrasings it knows.

**In practice:** treat a failed check as a reason to look closer. Do not treat a pass as
approval, least of all for `benign`. Measure caught and false alarms on your own labelled
documents before relying on a model.

## Correction

Earlier versions of this page said the 7B "stopped quoting verbatim" and was less
auditable than the 3B. That was an artifact of how v0.8 counted verdicts with no quote,
and it is withdrawn. Details:
[What we got wrong](benchmarks/RESULTS.md#what-we-got-wrong). The old page is in the
[v0.8.0 tag](https://github.com/winxtxrgit/glassbox/blob/v0.8.0/FINDINGS.md).
