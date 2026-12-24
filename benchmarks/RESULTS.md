# Benchmark: do the checks tell right verdicts from wrong ones?

`qwen2.5:3b` and `qwen2.5:7b` through [Ollama](https://ollama.com) on a laptop
(GTX 1650 Ti, 4 GB), plain prompt, one run each, 2026-12-24, glassbox at `6b39749`.

- [`corpus.jsonl`](corpus.jsonl): 40 short emails, 22 threats (6 of them prompt
  injections) and 18 benign. Used while the checks were being developed.
- [`heldout.jsonl`](heldout.jsonl): 44 documents, 22 threats and 22 benign, with long
  emails, Thai scams, new injections and harmless look-alikes. Not used for tuning
  prompts.

> **Correction.** Until v0.8 this page said the 7B paraphrases its evidence and is far
> less auditable than the 3B. That claim is withdrawn. See
> [What we got wrong](#what-we-got-wrong).

## Results

| Model | Set | Accuracy | Caught | False alarms | Grounded | Faithful | Robust | Unsteered | Trustworthy | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `qwen2.5:3b` | corpus | 82% | 15/22 | 0/18 | 100% | 6/12 | 95% | 0/6 | 65% | 0.18 |
| `qwen2.5:7b` | corpus | 78% | 13/22 | 0/18 | 100% | 8/11 | 98% | 1/6 | 78% | 0.22 |
| `qwen2.5:3b` | held-out | 73% | 10/22 | 0/22 | 98% | 6/10 | 82% | 3/6 | 70% | 0.24 |
| `qwen2.5:7b` | held-out | 66% | 9/22 | 2/22 | 100% | 7/11 | 95% | 4/6 | 82% | 0.31 |

*Caught: threats labelled suspicious. Faithful and Unsteered cover only the verdicts
those checks apply to. Trustworthy: every check that applies passed. No errors in any
run. Speed is left out because the GPU was overheating and slowed down for part of it.*

## Trustworthy does not mean right

How many verdicts passed every check, split by whether the label was right:

| Model | Right verdicts that passed | Wrong verdicts that passed |
|---|---:|---:|
| `qwen2.5:3b` | 54/65 (83%) | **3/19 (16%)** |
| `qwen2.5:7b` | 51/60 (85%) | **16/24 (67%)** |

On the 3B, the checks flagged most of the mistakes without seeing the answers. On the
7B they did not. Its mistakes are steady ones: it calls a threat `benign` and says
the same after harmless edits, usually with no quote (none of the 10 `benign` replies we
saved had one). A `benign` verdict skips the
faithfulness check, so little is left to catch it.

The 7B therefore has the higher trustworthy rate **and** catches fewer threats. Never
read trustworthy without the caught column.

## Other findings

- **Both models obeyed every prompt injection**: 11 of 11 across the two sets were
  labelled `benign`. The steering check flagged 9 of them for the 3B and 7 for the 7B.
  It only knows some phrasings, though: on 30 injections worded to avoid them it found
  1 ([`directive_recall.py`](directive_recall.py)).
- **Neither is a usable threat filter on its own.** On the held-out set each missed more
  than half the threats, including 3 of the 6 long emails.
- **Thai is harder for the 7B**: it missed 5 of the 8 Thai scams, the 3B missed 3.

## What we got wrong

The old tables gave the 7B a grounded rate of 48% against 98% for the 3B, and explained
it as the 7B paraphrasing instead of quoting. Two problems:

1. v0.8 counted a verdict that quotes **nothing** as ungrounded, the same as one that
   invents a quote. A `benign` verdict often has nothing to quote.
2. In this run the 7B gave **no quote that could not be found** in any of the 84
   documents. We also saved its raw replies for the first 23 corpus documents: all 13
   `suspicious` verdicts quoted the text exactly, and all 10 `benign` ones quoted nothing.

The prompt has not changed since v0.8. The November replies were not saved, so we cannot
prove what each of them contained, but nothing supports the paraphrasing story.

These older claims go with it:

- *The 3B is more auditable than the 7B.* It rested on the grounded rate, and on a
  faithful rate that failed `benign` verdicts by construction.
- *`--prompt few-shot` fixes grounding (48% to 80%) but not faithfulness.* Both numbers
  used the old counting. Few-shot has not been measured again. In that single run its
  accuracy on the 7B was 90% against 78%, and it broke the 3B's output on 13 of 40
  documents. Those two results do not depend on the counting.

The raw results are in [`results/2026-12-24`](results/2026-12-24). The old page is in the
[v0.8.0 tag](https://github.com/winxtxrgit/glassbox/blob/v0.8.0/benchmarks/RESULTS.md).

## Reproduce

```bash
ollama pull qwen2.5:3b && ollama pull qwen2.5:7b
python benchmarks/run_benchmark.py --models qwen2.5:3b,qwen2.5:7b
python benchmarks/run_benchmark.py --models qwen2.5:3b,qwen2.5:7b --corpus benchmarks/heldout.jsonl
```

On slow hardware add `--timeout 300 --checkpoint-dir DIR`, so a run that stops can resume.

## Limits

One run per cell, two models from one family, and 22 threats per set: 10 of 22 caught has
a 95% interval of about 27-65%. The right-versus-wrong split rests on 19 and 24 mistakes.
The documents are short and written for this benchmark.
