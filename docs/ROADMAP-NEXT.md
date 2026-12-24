# What comes next

Written 2026-12-24. Order matters: each step gives the next one something it can
be measured against.

## 1. Release v0.9.0

- [ ] Re-run the 3B and 7B on `corpus.jsonl` and `heldout.jsonl` with the current
      metric. The published tables still use the strict pre-0.9 faithfulness reading.
- [ ] Update `RESULTS.md`, `FINDINGS.md`, the README and the launch drafts. Always
      show caught and false alarms next to trustworthy.
- [ ] Release, then publish the launch posts. The story: the model that missed the
      most threats posted the best trustworthy rate.

## 2. v0.10: measurements worth trusting

- [ ] **Bigger corpus.** Each set has only 22 threats. Catching 15 of 22 has a 95%
      interval of roughly 47-84%, too wide to separate similar models. Target: 100+
      threats, including Thai.
- [x] **A second way to erase** (`probe --replace`).
- [ ] Run `benchmarks/compare_erasure.py` on real models and report the agreement.
- [ ] **Steering recall.** Directives are found by pattern matching. Measure how many
      injections with unseen wording it finds.
- [ ] Why few-shot does not improve faithfulness
      ([#7](https://github.com/winxtxrgit/glassbox/issues/7)).

## 3. glassbox-tune: a small model that is easier to audit

Fine-tune `qwen2.5:1.5b`, using glassbox to filter the training data and to score
the result.

**Goal:** caught and trustworthy at least as good as `qwen2.5:3b`, with no more false
alarms. Trustworthy alone is not a goal: a model that always answers `benign` would
do well on it.

1. Freeze the test sets. `heldout.jsonl` is never used for training or tuning.
2. Build a synthetic training set, including benign look-alikes.
3. Keep only teacher answers that have the right label and pass `audit`.
4. Add counterfactual pairs: the same document with and without its evidence.
5. QLoRA, then export to GGUF for Ollama.
6. Evaluate on the frozen sets, plus new documents written after training, to check
   that the model did not just learn to please the metric.

## Later

- Raspberry Pi: upgrade the service to v0.9 and repeat the edge benchmark.
