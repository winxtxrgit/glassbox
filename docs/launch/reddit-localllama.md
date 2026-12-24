# r/LocalLLaMA draft

> Post after v0.9.0 is on PyPI. Text post.

## Title

```
I checked whether Qwen 2.5's explanations hold up. For the 7B, 16 of 24 wrong answers still passed every check.
```

## Body

I built a small open-source tool (glassbox) that makes a local model quote its evidence
word for word, then checks that the quotes exist, that deleting them changes the verdict,
that harmless edits do not, and that the document did not tell the model what to say.

I ran `qwen2.5:3b` and `qwen2.5:7b` on 84 labelled phishing, benign and injection documents:

| | 3B | 7B |
|---|---:|---:|
| Threats caught | 25/44 | 22/44 |
| False alarms | 0/40 | 2/40 |
| Right verdicts that passed every check | 54/65 | 51/60 |
| **Wrong verdicts that passed every check** | **3/19** | **16/24** |
| Prompt injections obeyed | 11/11 | 11/11 |

For the 3B the checks catch most mistakes. The 7B's mistakes are steady "benign" answers,
usually with no quotes, so there is little to test.

**Correction:** v0.8 of the tool said the 7B paraphrases its evidence. That was my metric
counting "no quote" as "invented quote". In this run every quote it gave was real.

**Limits:** one run per model, 22 threats per set, short documents. I would like to see
results from bigger models if you have the VRAM.

Repo (MIT): https://github.com/winxtxrgit/glassbox

```bash
pip install glassbox-audit
ollama pull qwen2.5:3b
glassbox audit email.txt --model qwen2.5:3b
```
