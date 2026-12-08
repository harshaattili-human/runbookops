# RunbookOps

A database connection pool is full and requests are piling up. Should someone raise the limit, or look for a connection that never came back? RunbookOps takes an incident description, suggests a service area, and shows the exact runbook passage behind its answer. You can open the cited lines and decide whether the suggestion holds up.

[See the workbench](docs/images/connection-pool.png) · [Read the runbook](data/runbooks/database-pool.md) · [Run locally](#run-locally)

## The right document, the wrong paragraph

One recorded case asks what to identify **before increasing the pool size**. The system found the database-pool runbook. Its answer quoted the *Verification* section: watch pending requests drain and latency recover. Useful after a fix, but it doesn't tell you what to investigate first.

The answer was on the **second** source card: “Identify the slow query or leaked connection before proposing a larger pool.” The workbench lets you read that card, but only marks the first one as cited. A hit on the right document would have counted this as a success and hidden the mistake.

From a checkout, read the actual saved question, answer, card order and annotated lines using Python 3.12. This command needs no package installation or model download:

```sh
PYTHONPATH=backend python3 -m runbookops.passage_availability --case database-pool
```

Try `--case pod-startup` next. There, **none** of the returned cards included the annotated lines. [The ranking trace](docs/inspecting-passages.md) explains why showing more cards would address only some misses. These commands read recorded synthetic validation responses; the live app below accepts new descriptions.

<details>
<summary>See a different pool incident in the live workbench</summary>

![RunbookOps suggests Database for a pool timeout. The first card cites Symptoms, lines 5–7; the other three passages remain available to inspect.](docs/images/connection-pool.png)

Desktop Chromium [captured this screen in CI](https://github.com/harshaattili-human/runbookops/actions/runs/47846333111) using the **Connection pool** sample, not the validation question above.

</details>

## Run locally

From the repository root, with Docker:

```sh
docker build -t runbookops .
docker run --rm -p 127.0.0.1:8000:8000 runbookops
```

Open [the workbench](http://127.0.0.1:8000), choose **Connection pool**, then open the cited card. Try **Missing information** to see the app withhold guidance when a related runbook lacks sufficient coverage. The default extracts text locally; no cloud key or LLM is required. The app never executes remediation.

[Python and frontend setup](docs/local-development.md) · [Recorded browser demo](docs/recorded-demo.md) · [API docs when running](http://127.0.0.1:8000/docs)

## Where the engineering decisions live

| Decision | Evidence to inspect |
| --- | --- |
| Keep routing separate from retrieval. A wrong service label should not hide the right runbook. | The [service](backend/runbookops/service.py) combines a TF-IDF/logistic-regression classifier with an independent [BM25 and TF-IDF retriever](backend/runbookops/retrieval.py). The [model card](docs/model-card.md) separates grouped routing scores from answer quality. |
| Withhold an answer when the evidence is weak. Matching the units alone still isn't enough. | In an [eight-pair diagnostic](docs/quantity-challenge.md), a quantity rule accepted the download worker's timeout when asked about the upload worker. It got both decisions right in only one pair. The rule stayed out of the app. |
| Keep a citation attached to the document version that produced it. | A source read with a stale hash returns a conflict. [Source inspection](docs/review-guide.md#source-versions) and the [Spring client](docs/spring-client.md) show what the caller does next. |

[Technical review guide](docs/review-guide.md) · [Design decisions](docs/decisions.md) · [Tests and contributing](CONTRIBUTING.md) · [Roadmap](docs/roadmap.md)

Harsha Attili's independent portfolio project, developed with AI assistance. All incidents and runbooks are synthetic. This is a local prototype; real-incident accuracy and live LLM answer quality have not been established. [Data provenance](data/README.md).

**Companion project:** [ReconLedger](https://github.com/harshaattili-human/reconledger) applies the same concern for inspectable evidence to a different problem: what happens when two transaction feeds disagree and two reviewers try to resolve the same exception?
