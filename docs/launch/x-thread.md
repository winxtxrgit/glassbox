# X / Twitter thread draft

> Post after v0.9.0 is on PyPI. Keep each under 280 characters.

**1/**
I published a finding about LLM explanations. Then I found out my own metric had made it up.

Here is what went wrong, and what the corrected numbers show.

**2/**
glassbox makes a local LLM quote its evidence, then checks:

• do the quotes exist?
• does deleting them change the verdict?
• does it survive harmless edits?
• did the document tell it what to say?

**3/**
I had said Qwen 2.5 7B paraphrases its evidence: 48% grounded, against 98% for the 3B.

But I was counting "no quote" the same as "invented quote". Fixed and re-run, the 7B scores 100%.

**4/**
The corrected result, on 84 labelled documents.

Wrong verdicts that still passed every check:

3B: 3 of 19
7B: 16 of 24

**5/**
The 7B's mistakes are steady. It calls a threat "benign", usually with no quote, and says it again when the text is edited.

Without evidence, there is little to check.

**6/**
Both models also obeyed 11 of 11 prompt injections.

The tool flags many of them, but by pattern. On 30 I worded to avoid the patterns, it found 1.

**7/**
A failed check is a reason to look closer. A pass is not approval.

MIT, local, no dependencies in the core. Small benchmark, so try it on your models:
https://github.com/winxtxrgit/glassbox
