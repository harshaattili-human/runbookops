# API routing taxonomy experiment

RunbookOps currently routes authentication, authorization and API dependency failures
to one `api-security` category. This experiment tested the roadmap proposal to split
that label without changing the live service.

## Candidate and protocol

The existing 18 API descriptions were relabeled in memory. Expired tokens, audience
configuration and missing permissions became `api-access`. Signing-key discovery,
downstream timeouts and circuit-breaker failures became `api-reliability`. The latter
boundary treats key rotation as reliability of the identity dependency; it does not
reclassify signature verification as a non-security concern.

No descriptions were added or edited. Each candidate class therefore has nine
descriptions from three scenario groups. Three-fold `StratifiedGroupKFold` keeps all
three paraphrases for a scenario together and places one whole scenario from each new
API class in every test fold. The original five-label model is evaluated on those same
row indices for context. This reuses the authored training corpus and is a diagnostic,
not a fresh holdout or a model-selection claim.

Reproduce it with:

```bash
python -m runbookops.taxonomy_experiment
python -m pytest -q tests/test_taxonomy_experiment.py
```

## Result and decision

| Grouped forced-label result | Macro F1 | API access F1 | API reliability F1 |
| --- | ---: | ---: | ---: |
| Original five labels on candidate-selected folds | 0.913 | n/a | n/a |
| Six-label candidate | 0.702 | 0.571 | 0.000 |

The candidate is rejected. None of the nine held-out reliability descriptions were
routed correctly. Timeout descriptions moved toward database, circuit-breaker
descriptions toward messaging, and signing-key rotation toward workflow or access.
Those failures show that the current sparse word features learn the individual
scenario vocabulary rather than a stable cross-scenario API-reliability concept.

The live dataset, classifier, thresholds and public API remain unchanged. The full
confusion matrices, fold membership and every error are retained in
[`reports/taxonomy-split-2026-12-17.json`](../reports/taxonomy-split-2026-12-17.json).
The numbers come from 90 synthetic, AI-assisted descriptions across 30 scenario
groups. They are not real-incident accuracy and do not evaluate abstention, retrieval
or answer quality.

## Next step

A future split needs independently authored reliability scenarios with vocabulary
that crosses failure types, followed by a newly frozen evaluation set. Adding
paraphrases that merely repeat “API reliability” would make the label easier without
showing useful generalization. Until that evidence exists, keeping the broader label
is safer than publishing a more detailed but unvalidated route.
