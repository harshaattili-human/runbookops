# Run the workbench from source

Use Python 3.12 and Node.js 24. From a checkout:

```sh
python -m venv .venv
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e '.[dev]'
cd frontend
npm ci
npm run build
cd ..
python -m uvicorn runbookops.api:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000> for the built workbench or <http://127.0.0.1:8000/docs> for the API. For frontend development, run `npm run dev` in a second terminal from `frontend/`; Vite proxies `/api` to the local backend.

```sh
curl http://127.0.0.1:8000/api/triage \
  -H 'Content-Type: application/json' \
  -d '{"query":"Kafka consumer lag keeps rising and the group rebalances repeatedly."}'
```

An editable installation uses the checkout's `data/` and `reports/`. For a non-editable installation set `RUNBOOKOPS_ROOT` to the checkout's absolute path. Operators can also select [a pinned corpus release](index-refresh.md) at startup.

For optional synthesis, start a local Ollama instance with an already installed model. Set `OLLAMA_MODEL` to its name before starting the API, then select **Use configured local LLM**. The default `OLLAMA_BASE_URL` is `http://127.0.0.1:11434`. [Provider limits and fallback](ollama-boundary.md) and the [generation deadline](generation-deadline.md) document the behavior. Citation-ID checks do not verify a generated statement.

See [contributing](../CONTRIBUTING.md) for the validation-only evaluation, test and build commands; [container checks](container-checks.md) for packaging; and [dependency audits](dependency-audits.md) for their scope. Keep the unauthenticated demo on loopback.
