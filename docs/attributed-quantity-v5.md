# Attributing a configured quantity to the requested setting

The first configured-quantity probe accepted any compatible unit in the cited
passage. It therefore accepted a write timeout when the request asked for a read
timeout, and a retired value when the request asked for the current value. That
rule remains outside the application.

This follow-up candidate requires four things in the cited extractive answer:

- a numeric duration or memory value with compatible units;
- the component named in the request;
- the requested timeout modifier when one is present; and
- an applicable configuration relation, excluding sample, retired, observed and
  negated values.

The implementation is a fixed lexical rule in
[`attributed_quantity.py`](../backend/runbookops/attributed_quantity.py). It does
not read case IDs, labels, expected values or other retrieved passages. Ranking,
the corpus, the classifier and the existing answerability policies stay fixed.
The application does not use this candidate.

## Development and regression checks

The [development fixture](../data/diagnostics/attributed-quantity-development.json)
contains ten same-author synthetic pairs. Each pair keeps a request fixed and
changes whether the supplied passage attributes a usable value to the requested
component and setting. The candidate matched the supported value and withheld the
negative in 10/10 pairs. These examples and the rule were authored together, so
that result is a mechanism check rather than independent quality evidence.

The earlier eight-pair [configured-quantity challenge](quantity-challenge.md) was
already visible while this candidate was designed. The fixed candidate matched the
supported value and withheld the negative in 7/8 pairs. It still refuses “four
seconds” because the rule accepts numeric literals only. This regression result is
useful, but it is not a fresh holdout result.

## V5 validation

The [validation receipt](../reports/attributed-quantity-validation-v5.json) invokes
the actual extractive service after verifying the candidate, runtime, dataset,
corpus and baseline hashes. It retains every response and candidate decision.

| Policy | Expected document and answered | Cited span covered and answered | Unsupported answered | Fully correct pairs |
| --- | ---: | ---: | ---: | ---: |
| Current runtime | 10/10 | 6/10 | 6/10 | 1/10 |
| Fixed candidate | 10/10 | 6/10 | 4/10 | 3/10 |

The two changed validation decisions are both unsupported configured-quantity
requests. No supported validation request exercises this rule, so the unchanged
supported counts do not measure false refusals for supported quantity questions.
The separate development pairs cover that mechanism but are authored, not
independent evidence.

## Held-out result — December 17, 2026

The [publication pin](../data/evaluation/attributed-quantity-holdout-v5.json) was
published in commit [`7ed3930`](https://github.com/harshaattili-human/runbookops/commit/7ed39302fd4570d967fb2084ac72270f10d5d20a)
before running the fixed comparison from merged checkpoint `cdf9f02057a19680b463229e335f23fad3cf0aae`.
The [first-score receipt](../reports/attributed-quantity-holdout-v5.json) records
all 20 queries (ten same-author synthetic pairs), the exact environment and input
hashes. The command was `PYTHONPATH=backend python scripts/score_quantity_holdout_v5.py --confirm-first-score`
with installed dependencies on the verified checkout. It reserves the receipt path
before inference and refuses to replace it. Do not rerun it on this exposed suite.
Python 3.12.16, scikit-learn 1.8.0, NumPy 2.3.5, FastAPI 0.142.2 and HTTPX2 2.16.0
ran on Linux x86_64/glibc 2.41.

| Policy | Supported answered | Expected document and answered | Cited span covered and answered | Unsupported answered | Fully correct pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current runtime | 10/10 | 10/10 | 6/10 | 5/10 | 3/10 |
| Fixed candidate | 10/10 | 10/10 | 6/10 | 5/10 | 3/10 |

The rule recognized no duration or memory request in the held-out queries. It
changed no decisions. The five unsupported answers (IDs 02, 05, 06, 08, 10) ask for
a cache interval, a private message body, heap-dump object values, an image digest
and database repair SQL, respectively. The supported passage misses are IDs 02
(auth-tokens, required line 12, cited 5–7), 04 (database-pool, 9 vs 5–7), 09
(workflow-jobs, 10 vs 5–7), and 10 (workflow-routing, 10 vs 5–7).

**Decision:** the candidate did not meet the preregistered adoption criterion and
remains offline. This holdout did not exercise its proposed quantity gate, so it
cannot establish the gate's held-out effectiveness or false-refusal rate. V5 is
now exposed. Use a separately frozen suite for future changes; the runtime,
corpus, classifier and ranking are unchanged.

## Reproduce validation only

From an installed checkout:

```sh
PYTHONPATH=backend python -m runbookops.attributed_quantity > /tmp/attributed-development.json
diff -u reports/attributed-quantity-development.json /tmp/attributed-development.json
PYTHONPATH=backend python -m runbookops.quantity_candidate_v5 \
  --split validation --output /tmp/attributed-validation-v5.json
python -m unittest tests.test_attributed_quantity tests.test_quantity_candidate_v5
```

The validation receipt records Python 3.12.16, scikit-learn 1.8.0, NumPy 2.3.5,
FastAPI 0.142.2 and HTTPX2 2.16.0 on Linux x86_64. Request IDs, durations and the
timestamp vary on reproduction. These small synthetic checks do not establish
production accuracy, semantic entailment or live-model quality.

Optional exercise: why does finding the right unit fail to show that a number
belongs to the requested component, setting and active configuration?
