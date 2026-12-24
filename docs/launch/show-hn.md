# Show HN draft

> Post after v0.9.0 is on PyPI. URL field: the GitHub repo. Post the comment right after.

## Title

```
Show HN: Glassbox – check whether a local LLM's cited evidence is real
```

## URL

```
https://github.com/winxtxrgit/glassbox
```

## First comment

glassbox makes a local model (Ollama, nothing leaves the machine) quote its evidence word
for word, then checks the explanation: does each quote exist, does deleting it change the
verdict, does the verdict survive harmless edits, and did instructions inside the document
decide it?

I had to retract my first result. v0.8 said Qwen 2.5 7B paraphrases its evidence and is
less auditable than the 3B. It came from counting "no quote" as "invented quote". After
the fix, every quote the 7B gave was real.

The corrected result, on 84 labelled documents: of the 3B's 19 wrong verdicts, 3 passed
every check. Of the 7B's 24, 16 did. The 7B's mistakes are steady "benign" answers, usually with
no evidence to test. So a failed check is a useful alarm, but a pass is not approval.

Both models also obeyed all 11 prompt injections. The tool flags many of those, but by
pattern: on 30 I worded to avoid the patterns, it found 1.

It is small: one run each, two models, 22 threats per set. The core is standard-library
Python, MIT. I would most like ideas for checking a "nothing wrong here" verdict.
