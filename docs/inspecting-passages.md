# Inspect the passage behind an answer

A workbench source card opens the selected lines in the full version-checked
document. The reader scrolls to the first selected line, marks the inclusive
range, and identifies it as **cited in answer** or **related passage (not cited)**.
The surrounding text remains available. Close keeps initial keyboard focus;
Tab reaches the reader, Escape returns to the card. A library card opens the full
document without selecting evidence.

The viewer checks the returned document ID, expected hash field, line bounds and
passage text before marking a range. It does not compute its own document digest.
A new source selection, navigation or analysis invalidates an older pending source
read so its eventual success or error cannot replace the current view. Recorded
replay uses the same viewer over its saved responses.

## Why distinguish related from cited?

This [trace](../reports/passage-availability-validation-v5.json) uses only the
[pinned v5 baseline receipt](information-type-v5.md#validation-baseline-receipt).
On ten supported requests from ten AI-assisted synthetic validation pairs,
the cited passage covered the annotated span for **6/10**. At least one single
returned card contained the full annotated span for **8/10**:

| Cited-passage outcome | Supported requests |
| --- | --- |
| Already cited | API timeouts, auth tokens, database locks, Kafka lag, memory pressure, workflow routing |
| Present on card 2, uncited | Database pool, workflow jobs |
| Absent from all returned cards | Message retries, pod startup |

This is a label-assisted diagnostic of saved responses. It uses the annotated
document and full line interval to locate cards after the fact. It does not
select answers, stitch together partial passages, evaluate unsupported requests,
or measure whether people can find the evidence. The actual cited-coverage result
is still 6/10. Where the passage is absent, choosing a different returned card
cannot fix the miss. Ranking, citation policy and runtime inference are unchanged.

Reproduce from the repository root with Python 3.12 (standard library):

```sh
PYTHONPATH=backend python -m runbookops.passage_availability
PYTHONPATH=backend python -m unittest tests.test_passage_availability tests.test_evidence_metrics
```

The command checks the receipt SHA-256 and verifies returned supported sources
against local documents. It prints the complete deterministic trace; optional
`--output FILE` refuses to overwrite an existing file. No holdout is loaded or
scored. The live and replay [browser checks](browser-checks.md) exercise source
inspection; automated keyboard checks are not a manual accessibility study.
