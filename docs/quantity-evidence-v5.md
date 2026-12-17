# Can the cited passage supply a configured quantity?

A runbook that says to compare two timeouts does not supply the configured timeout
in a particular caller. We tested a narrow refusal rule on the saved extractive
answers from [v5 validation](information-type-v5.md). Ranking and the baseline
refusals stay fixed. The rule does not run in the application.

For an explicit request for a configured timeout or heap/memory limit, look in
the cited answer body for a numeric literal with duration or memory units,
respectively. Withhold the answer if the literal is absent. Other requests retain
their baseline decision. The implementation uses the existing final-clause
extractor, two fixed unit patterns and no learned model. It does not consult
case IDs, labels, annotations or other retrieved cards. A request-only comparison
withholds every targeted request without reading the passage. This comparison
isolates whether evidence inspection changed any decision.

| Policy | Supported answered | Expected document and answered | Cited span covered and answered | Unsupported answered | Fully correct pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen runtime baseline | 10/10 | 10/10 | 6/10 | 6/10 | 1/10 |
| Request only | 10/10 | 10/10 | 6/10 | 4/10 | 3/10 |
| Request and cited quantity | 10/10 | 10/10 | 6/10 | 4/10 | 3/10 |

All twenty decisions agree between the two experimental rules. The only
targeted requests asked for the first caller's configured connection timeout or
the container's configured heap limit. Neither extract contained the requested
quantity. The four remaining unsupported answers concern the blocker's live
transaction age, an offset command, approval to retry, and a migration script.
No supported request in these ten same-author, AI-assisted synthetic validation
pairs asked for a configured quantity. The aggregate change cannot establish
that reading passages helps versus simply refusing that request type.

A controlled fixture supplies the same request for a read timeout with different
cited texts. A 504 status or a memory quantity does not pass; an explicit
read timeout of 0.5 seconds does. A **write** timeout of 90 ms also passes,
incorrectly. The same dimension cannot establish the entity, current value,
negation, or applicability of an example. Worded values, unitless conventions
and other request forms can also be missed. These authored fixtures exercise
the mechanism; they are not extra evaluation pairs.

**Decision:** keep this as a validation experiment. Do not promote either rule
or spend the frozen v5 holdout on this evidence. First build a separate challenge
with supported value requests and passages containing plausible values for the
wrong entity. Preserve the frozen corpus and evaluation splits.

Reproduce from an installed checkout (local run: Python 3.12.16, Linux x86_64):

```sh
PYTHONPATH=backend python -m unittest tests.test_quantity_probe tests.test_evidence_metrics
PYTHONPATH=backend python -m runbookops.quantity_probe
```

The [result](../reports/quantity-evidence-validation-v5.json) records all decisions,
type counts, the probe hash and the immutable baseline receipt hash. The replay
checks that receipt before parsing, verifies the returned source text against
the local documents and scores only the saved validation responses. See the
[baseline protocol](information-type-v5.md#validation-baseline-receipt) for the
original environment, annotations and complete response bodies.

The [follow-up diagnostic](quantity-challenge.md) now supplies contrasting passages
for identical quantity requests and separates passage eligibility from whether the
matched literal is the requested value.

The later [attributed-quantity candidate](attributed-quantity-v5.md) requires the
requested component, setting and an applicable configuration relation around the
numeric value. It is published with validation-only evidence; the application is
unchanged and the v5 holdout remains unscored.
