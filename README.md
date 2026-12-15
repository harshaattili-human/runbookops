# RunbookOps

[![Project checks](https://github.com/harshaattili-human/runbookops/actions/workflows/ci.yml/badge.svg)](https://github.com/harshaattili-human/runbookops/actions/workflows/ci.yml)

RunbookOps is a local incident-triage prototype. It suggests a service area, retrieves relevant Markdown runbook passages, and shows the source lines used for its answer. The default path is extractive and does not require a cloud service or model download.

![RunbookOps workbench showing a database connection-pool incident and cited source lines.](docs/images/connection-pool.png)

## What it does

- Routes an incident with a TF-IDF and logistic-regression classifier.
- Searches all runbooks with a fixed BM25 and TF-IDF hybrid score. Routing does not filter retrieval.
- Returns source passages with line numbers and a hash of the indexed document.
- Withholds guidance when document coverage is weak or the request asks for information the runbook does not contain.
- Supports an optional local Ollama adapter. Invalid, incomplete, or uncited output falls back to the extractive answer.
- Serves a React and TypeScript workbench for triage, source inspection, and evaluation results.

The application never executes remediation commands or changes infrastructure.

## Run locally

From the repository root:

```sh
docker build -t runbookops .
docker run --rm -p 127.0.0.1:8000:8000 runbookops
```

Open <http://127.0.0.1:8000>. Choose **Connection pool** to inspect a cited passage. Choose **Missing information** to see the service decline a related request that lacks enough support.

For Python and frontend setup without Docker, see [local development](docs/local-development.md). API documentation is available at <http://127.0.0.1:8000/docs> while the service is running.

## Inspect a known retrieval failure

The saved `database-pool` validation case finds the expected runbook but cites the wrong section. The supporting sentence appears on a different returned card.

```sh
PYTHONPATH=backend python3 -m runbookops.passage_availability --case database-pool
```

Run the command again with `--case pod-startup` to inspect a case where the annotated answer is absent from every returned card. These are recorded synthetic validation responses, not live inference. The [passage trace](docs/inspecting-passages.md) explains the ranking behavior and remaining gap.

## Architecture

| Part | Implementation |
| --- | --- |
| Routing | [TF-IDF and logistic regression](backend/runbookops/classifier.py) with term contributions and a review threshold |
| Retrieval | [Markdown section indexing](backend/runbookops/retrieval.py) with BM25 and TF-IDF cosine scores |
| Answer construction | [Coverage and request-target checks](backend/runbookops/service.py), extractive answers, and an optional local provider |
| API | [FastAPI application](backend/runbookops/api.py) with bounded triage requests and version-aware source reads |
| Workbench | [React and TypeScript frontend](frontend/src/main.tsx) built with Vite |

## Tests

The main local checks are:

```sh
python -m pytest -q
python -m runbookops.evaluate
cd frontend
npm ci
npm test
npm run build
```

CI also runs live and recorded browser workflows, container checks, dependency audits, the Spring Boot client example, and validation-only answerability commands. See [CONTRIBUTING.md](CONTRIBUTING.md) for the complete command list and [the review guide](docs/review-guide.md) for what each check establishes.

## Known limitations

- The incidents and runbooks are authored synthetic fixtures. Real-incident quality has not been measured.
- Retrieval and answerability are lexical. The service can find the right document and still cite the wrong passage.
- The optional local-model path has transport and citation checks, but no live-model quality evaluation.
- The stock API has no authentication or tenant boundary and should remain local.
- Corpus releases are versioned, but coordinated multi-process rollout is an operator responsibility.
- Browser automation does not replace physical-device or manual assistive-technology testing.

See [known issues](docs/known-issues.md) for current failure modes and [the roadmap](docs/roadmap.md) for planned work.

## Project notes

[Design decisions](docs/decisions.md) · [Model card](docs/model-card.md) · [Recorded demo](docs/recorded-demo.md) · [Spring Boot client](docs/spring-client.md) · [Companion project: ReconLedger](https://github.com/harshaattili-human/reconledger)

Independent portfolio project by Harsha Attili, developed with AI assistance. All incident and runbook data is synthetic; see [data provenance](data/README.md).
