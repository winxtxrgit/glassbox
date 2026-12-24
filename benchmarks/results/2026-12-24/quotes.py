"""Save every raw quote a model gives on a corpus: was it missing, or paraphrased?"""

import json
import sys
from pathlib import Path

from glassbox.backends import OllamaBackend
from glassbox.triage import TriageError, triage

model, corpus, out = sys.argv[1:4]
backend = OllamaBackend(model=model, timeout=300)
with open(out, "w", encoding="utf-8") as sink:
    for line in Path(corpus).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        rec = {"id": row["id"], "truth": row["label"]}
        try:
            v = triage(row["document"], backend)
            rec |= {
                "label": v.label,
                "confidence": v.confidence,
                "quotes": [[c.quote, c.verified] for c in v.citations],
            }
        except TriageError as error:
            rec["error"] = str(error)
        sink.write(json.dumps(rec, ensure_ascii=False) + "\n")
        sink.flush()
