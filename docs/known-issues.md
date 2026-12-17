# Known issues

This page lists current product and evidence gaps. Detailed experiment records remain in the linked documents.

## Passage support can fail after the correct document is found

The retriever can rank the expected runbook first while the cited passage misses the sentence that answers the request. The recorded `database-pool` case demonstrates this directly. In the `pod-startup` case, the annotated answer is absent from all returned cards.

The current runtime is unchanged by the validation-only passage candidates. The [v5 holdout comparison](attributed-quantity-v5.md) changed no decisions; the candidate remains offline and v5 is exposed. See [passage inspection](inspecting-passages.md), [the frozen dataset](information-type-v5.md), and [the latest negative experiment](passage-coverage-v5.md).

## Retrieval is lexical

BM25 and TF-IDF work well when the request shares vocabulary with a runbook. Paraphrases with different terms can miss relevant evidence. No semantic-retrieval comparison has been completed on a separately authored holdout.

## Optional generation is not a quality claim

The Ollama adapter bounds response bytes, enforces a complete response, and validates citation IDs. Those checks do not establish factual consistency or entailment. No live model has been evaluated for answer quality. See [the provider boundary](ollama-boundary.md).

## The stock API is local-only

The default service has no authentication, tenant isolation, or public-deployment configuration. Request and provider admission limits are process-local. Replicas multiply the configured capacity. See [triage admission](triage-admission.md) and [rate limits](rate-limits.md).

## Corpus rollout is not atomic across processes

One process can verify and publish a manifest-pinned corpus snapshot without replacing its current index on failure. Several processes still require an operator-managed rollout and can temporarily serve different generations. See [index refresh](index-refresh.md) and [the local rollout rehearsal](local-rollout.md).

## Accessibility evidence is incomplete

Automated Chromium, Firefox, and WebKit workflows cover keyboard focus, source scrolling, narrow layouts, and conflict recovery. Physical devices, touch behavior, and manual assistive-technology testing remain open. See [browser checks](browser-checks.md).

## Evaluation data is small and synthetic

The routing, retrieval, and answerability suites are authored fixtures. Published holdouts that have already been scored remain exposed and cannot support fresh improvement claims. The [model card](model-card.md) records the current denominators and limits.
