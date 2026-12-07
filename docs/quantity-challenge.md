# Does the number belong to the requested setting?

For the upload worker's connection timeout, one passage gives the download worker
40 ms and the upload worker 85 ms. Another gives only the download worker 40 ms.
The [published quantity probe](quantity-evidence-v5.md) permits both passages and
records 40 ms as its first matching literal in both. Only the first passage
answers the question, and its answer is 85 ms.

## Experiment

Eight synthetic questions each have two supplied passages: one states the
requested value and the other lacks it. The question is identical within a pair.
The [fixture](../data/diagnostics/configured-quantity-pairs.json) is an authored,
AI-assisted diagnostic designed after inspecting the rule. It is separate from
all retrieval corpora and validation/holdout splits. These are eight contrasts,
not sixteen independent incidents or a sample of their prevalence.

Treat each supplied passage as already retrieved and eligible for extraction.
Compare always allowing it, refusing on request type alone, and applying the
unchanged [published code](../backend/runbookops/quantity_probe.py) to the
question and passage. No IDs, roles, expected values or contrast labels enter
those decisions. There is no training, runtime triage, ranking or generation.
A pair succeeds only if the rule permits its supported passage **and** withholds
its unsupported passage. Separately compare the probe's first matching literal
with the annotated value quoted verbatim from the supported passage. This tests
the literal offered as evidence; the extractive app normally returns a whole
passage and does not output this diagnostic literal.

| Conditional decision | Supported allowed | Unsupported withheld | Both correct in same pair |
| --- | ---: | ---: | ---: |
| Allow every supplied passage | 8/8 | 0/8 | 0/8 |
| Refuse by request type | 0/8 | 8/8 | 0/8 |
| Require compatible units | 7/8 | 2/8 | 1/8 |

The unit check rejected the wrong-unit and omitted-value negatives. Only the
wrong-unit pair passed both decisions: the omitted-value pair's supported passage
spelled out “four seconds,” which the rule missed. It accepted all six negatives
containing compatible units: a different caller, a write instead of read
timeout, a retired limit, an unapplied example, an explicitly excluded limit
and observed usage instead of a cap.

On supported passages the first literal matched the annotated value in **4/8**.
Three accepted passages mentioned the other worker, the retired profile or
observed usage first; the fourth miss was the spelled-out value. The
[full report](../reports/configured-quantity-challenge.json) records both
decisions, both literal witnesses and the expected value for every pair.

**Decision:** keep the rule out of the application. Unlike saved v5 validation,
this diagnostic distinguishes looking for units from refusing every quantity
request. Neither the difference nor the low pair count estimates real-world
accuracy. A next experiment could require an attributable statement connecting
the named component and setting to its applicable value. Use disjoint development
examples and publish a fixed candidate before evaluating a fresh quality claim;
these deliberately exposed passages are failure examples. V5 holdout was not
read or scored by this command.

## Reproduce

From the repo root with project dependencies installed (recorded locally on
Linux x86_64, Python 3.12.16):

```sh
PYTHONPATH=backend python -m runbookops.quantity_challenge > /tmp/quantity-challenge.json
diff -u reports/configured-quantity-challenge.json /tmp/quantity-challenge.json
PYTHONPATH=backend python -m unittest tests.test_quantity_challenge tests.test_quantity_probe
```

The report includes hashes of the fixture and both source modules used for the
decision. The tests also distinguish identical marginal totals from correct
decisions on the same pair.
