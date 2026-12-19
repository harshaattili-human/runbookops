import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource/dm-sans/latin-400.css';
import '@fontsource/dm-sans/latin-600.css';
import '@fontsource/manrope/latin-700.css';
import {
  Activity,
  ArrowRight,
  BookOpen,
  Check,
  ChevronRight,
  Clock3,
  FileText,
  FlaskConical,
  GitBranch,
  Layers3,
  Search,
  ShieldCheck,
  Terminal,
  X,
} from 'lucide-react';
import './style.css';

type Source = {
  id: string;
  document: string;
  document_hash: string;
  title: string;
  section: string;
  start_line: number;
  end_line: number;
  text: string;
  score: number;
  document_coverage: number;
  matched_terms: string[];
};
type Passage = { start: number; end: number; cited: boolean };
type OpenSource = { id: string; lines: string[]; passage?: Passage };

// Match Python str.splitlines(), including CRLF as one separator.
function sourceLines(content: string) {
  const lines = content.split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/);
  if (lines.at(-1) === '') lines.pop();
  return lines;
}

// The indexer joins the selected lines then calls Python str.strip().
function indexedText(lines: string[]) {
  return lines.join('\n').replace(/^[\p{White_Space}\x1c-\x1f]+|[\p{White_Space}\x1c-\x1f]+$/gu, '');
}

type Routing = {
  category: string;
  suggested_category: string;
  score: number;
  needs_review: boolean;
  distribution: { category: string; score: number }[];
  signals: { term: string; contribution: number }[];
};
type Result = {
  request_id: string;
  query: string;
  routing: Routing;
  answer: string;
  citations: string[];
  sources: Source[];
  mode: string;
  warning: string | null;
  answerability?: {
    status: 'sufficient' | 'insufficient' | 'no-match';
    coverage: number | null;
    threshold: number;
  };
  duration_ms: number;
};
type Evaluation = {
  classifier: {
    macro_f1: number;
    split: string;
    errors: { id: string; text: string; expected: string; predicted: string }[];
  };
  retrieval: {
    hit_rate_at_4_chunks: number;
    negative_abstention_rate: number;
    positive_cases: number;
    negative_cases: number;
  };
  limitations: string[];
};
type Overview = {
  documents: number;
  chunks: number;
  incidents: number;
  categories: string[];
  evaluation: Evaluation | null;
  runbooks: { id: string; title: string }[];
};
const samples = [
  {
    name: 'Connection pool',
    area: 'DATABASE',
    text: 'Requests time out acquiring a HikariPool database connection. Active connections are at the maximum and pending requests keep rising.',
  },
  {
    name: 'Consumer backlog',
    area: 'MESSAGING',
    text: 'Kafka consumer lag is increasing and the group keeps rebalancing. What should we inspect before considering a replay?',
  },
  {
    name: 'Stalled approval',
    area: 'WORKFLOW',
    text: 'A Camunda workflow service task exhausted its retries and the process instance is stuck after a downstream error.',
  },
  {
    name: 'Missing information',
    area: 'ANSWERABILITY',
    text: 'Redis cache keys disappear under memory pressure. How do I inspect and change its eviction policy?',
  },
  {
    name: 'Outside the corpus',
    area: 'ABSTENTION',
    text: 'How do I bake chocolate brownies for a birthday party?',
  },
];
const label = (v: string) => v.replaceAll('-', ' ');
const percent = (v: number) => (v * 100).toFixed(1) + '%';
const recordedDemo = Boolean((window as Window & { RUNBOOKOPS_DEMO?: boolean }).RUNBOOKOPS_DEMO);
const focusableSelector = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

class RequestError extends Error {
  constructor(readonly status: number) {
    super(`Request failed (${status}). Check the API and try again.`);
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, options);
  if (!response.ok) throw new RequestError(response.status);
  return response.json();
}

export function App() {
  const [page, setPage] = useState<'workbench' | 'library' | 'evaluation'>('workbench');
  const [query, setQuery] = useState(samples[0].text);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [overviewError, setOverviewError] = useState('');
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [useLlm, setUseLlm] = useState(false);
  const [openRunbook, setOpenRunbook] = useState<OpenSource | null>(null);
  const [docError, setDocError] = useState('');
  const [filter, setFilter] = useState('');
  const sourceDialogRef = useRef<HTMLElement | null>(null);
  const sourceRequest = useRef(0);
  const firstSelectedLine = useRef<HTMLDivElement>(null);
  const sourceTriggerRef = useRef<HTMLElement | null>(null);
  useEffect(() => {
    request<Overview>('/api/overview')
      .then(setOverview)
      .catch((e) => setOverviewError(e.message));
  }, []);
  useEffect(() => {
    if (!openRunbook || !sourceDialogRef.current) return;
    const dialog = sourceDialogRef.current;
    const previousFocus = sourceTriggerRef.current;
    const backdrop = dialog.parentElement;
    const background = Array.from(backdrop?.parentElement?.children ?? []).filter(
      (element): element is HTMLElement => element instanceof HTMLElement && element !== backdrop,
    );
    const previousInert = new Map(
      background.map((element) => [element, element.hasAttribute('inert')]),
    );
    background.forEach((element) => element.setAttribute('inert', ''));

    const focusable = () => Array.from(dialog.querySelectorAll<HTMLElement>(focusableSelector));
    (focusable()[0] ?? dialog).focus();

    // Scroll the reader only; keep Close focused and the background page stationary.
    const first = firstSelectedLine.current;
    if (first?.parentElement) {
      const reader = first.parentElement;
      reader.scrollTop += first.getBoundingClientRect().top - reader.getBoundingClientRect().top;
    }

    function handleDialogKey(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault();
        setOpenRunbook(null);
        return;
      }
      if (event.key !== 'Tab') return;
      const controls = focusable();
      if (!controls.length) {
        event.preventDefault();
        dialog.focus();
        return;
      }
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (event.shiftKey && window.document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && window.document.activeElement === last) {
        event.preventDefault();
        first.focus();
      } else if (!dialog.contains(window.document.activeElement)) {
        event.preventDefault();
        first.focus();
      }
    }

    window.document.addEventListener('keydown', handleDialogKey);
    return () => {
      window.document.removeEventListener('keydown', handleDialogKey);
      background.forEach((element) => {
        if (!previousInert.get(element)) element.removeAttribute('inert');
      });
      if (previousFocus?.isConnected) previousFocus.focus();
    };
  }, [openRunbook]);
  function clearAnalysis() {
    ++sourceRequest.current;
    setError('');
    setDocError('');
    setResult(null);
  }
  async function analyze(text = query) {
    if (busy) return;
    clearAnalysis();
    setBusy(true);
    try {
      setResult(
        await request<Result>('/api/triage', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query: text, use_llm: useLlm }),
        }),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Analysis failed.');
    } finally {
      setBusy(false);
    }
  }
  function navigate(next: typeof page) {
    ++sourceRequest.current;
    setDocError('');
    setPage(next);
  }
  async function openDocument(id: string, trigger: HTMLElement, selection?: { source: Source; cited: boolean }) {
    const ticket = ++sourceRequest.current;
    const expectedHash = selection?.source.document_hash;
    setDocError('');

    try {
      if (selection && !/^[0-9a-f]{64}$/.test(expectedHash ?? '')) throw new RequestError(409);
      const version = expectedHash ? `?expected_hash=${encodeURIComponent(expectedHash)}` : '';
      const document = await request<{ id: string; content: string; content_hash: string }>(
        `/api/runbooks/${encodeURIComponent(id)}${version}`,
      );
      if (ticket !== sourceRequest.current) return;
      if (expectedHash && document.content_hash !== expectedHash) throw new RequestError(409);
      if (document.id !== id) throw new Error('The returned runbook does not match the selected document.');
      const lines = sourceLines(document.content);
      let passage: Passage | undefined;
      if (selection) {
        const { start_line: start, end_line: end, text } = selection.source;
        if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) || start < 1 || end < start ||
            end > lines.length || indexedText(lines.slice(start - 1, end)) !== text) {
          throw new Error('The selected passage does not match these source lines. Run the incident again.');
        }
        passage = { start, end, cited: selection.cited };
      }
      sourceTriggerRef.current = trigger;
      setOpenRunbook({ id, lines, passage });
    } catch (e) {
      if (ticket !== sourceRequest.current) return;
      if (expectedHash && e instanceof RequestError && (e.status === 409 || e.status === 404)) {
        setDocError(
          e.status === 409
            ? 'This runbook changed since the analysis. Run the incident again to get current evidence.'
            : 'This runbook is no longer available. Run the incident again to find current evidence.',
        );
      } else {
        setDocError(e instanceof Error ? e.message : 'Could not open runbook.');
      }
    }
  }
  const evaluation = overview?.evaluation;
  return (
    <div className="shell">
      <aside className="sidebar">
        <a
          href="#"
          className="brand"
          onClick={(e) => {
            e.preventDefault();
            navigate('workbench');
          }}
        >
          <span className="brand-icon">
            <Layers3 size={22} />
          </span>
          Runbook<span>Ops</span>
        </a>
        <div className="workspace-label">INCIDENT TOOLS</div>
        <nav aria-label="Main navigation">
          <button
            className={page === 'workbench' ? 'active' : ''}
            onClick={() => navigate('workbench')}
          >
            <Terminal size={18} />
            Incident workbench
          </button>
          <button className={page === 'library' ? 'active' : ''} onClick={() => navigate('library')}>
            <BookOpen size={18} />
            Runbook library<span className="nav-count">{overview?.documents ?? '—'}</span>
          </button>
          <button
            className={page === 'evaluation' ? 'active' : ''}
            onClick={() => navigate('evaluation')}
          >
            <FlaskConical size={18} />
            Evaluation
          </button>
        </nav>
        <div className="sidebar-note">
          <span className="tiny-label">USING THE DEMO</span>
          <h3>Check the source lines</h3>
          <p>Choose a sample incident, then open a result to read the matching runbook passage.</p>
          <ShieldCheck size={23} />
        </div>
        <div className="profile">
          <span className="avatar">HA</span>
          <div>
            <strong>Harsha Attili</strong>
            <small>Independent portfolio project</small>
          </div>
        </div>
      </aside>
      <main>
        <header className="topbar">
          <span>
            Workspace <ChevronRight size={14} />{' '}
            <strong>
              {page === 'workbench'
                ? 'Incident triage'
                : page === 'library'
                  ? 'Knowledge base'
                  : 'Model evaluation'}
            </strong>
          </span>
          <span className="status">
            <i /> {recordedDemo ? 'Recorded demo' : 'Synthetic demo'}
          </span>
        </header>
        <div className="content">
          <div className="eyebrow">
            RUNBOOKOPS /{' '}
            {page === 'workbench' ? 'INVESTIGATE' : page === 'library' ? 'EXPLORE' : 'MEASURE'}
          </div>
          <div className="page-heading">
            <div>
              <h1>
                {page === 'workbench'
                  ? 'Incident workbench'
                  : page === 'library'
                    ? 'Runbook library'
                    : 'Evaluation results'}
              </h1>
              <p>
                {page === 'workbench'
                  ? 'Describe the failure to find a suggested service area and relevant runbook passages.'
                  : page === 'library'
                    ? 'Read or filter the synthetic runbooks used by the retriever.'
                    : 'Grouped classifier results and retrieval checks on the synthetic dataset.'}
              </p>
            </div>
            <span className="version">v0.1</span>
          </div>
          {overviewError && (
            <div role="alert" className="alert">
              Overview unavailable: {overviewError}
            </div>
          )}
          {error && (
            <div role="alert" className="alert">
              {error}
            </div>
          )}
          {docError && (
            <div role="alert" className="alert">
              {docError}
            </div>
          )}
          {recordedDemo && (
            <div className="inline-note">
              Interactive replay of actual API results. Choose a sample scenario; run the project
              locally to analyze your own text.
            </div>
          )}
          {page === 'workbench' && (
            <>
              <div className="stats-row">
                <div>
                  <BookOpen size={18} />
                  <strong>{overview?.documents ?? '—'}</strong>
                  <span>runbooks</span>
                </div>
                <div>
                  <Layers3 size={18} />
                  <strong>{overview?.chunks ?? '—'}</strong>
                  <span>evidence passages</span>
                </div>
                <div>
                  <GitBranch size={18} />
                  <strong>{overview?.categories.length ?? '—'}</strong>
                  <span>service areas</span>
                </div>
                <div>
                  <ShieldCheck size={18} />
                  <span>Read-only suggestions</span>
                </div>
              </div>
              <div className="work-grid">
                <section className="investigation">
                  <form
                    className="panel input-panel"
                    onSubmit={(e) => {
                      e.preventDefault();
                      void analyze();
                    }}
                  >
                    <div className="section-top">
                      <h2>
                        <span className="step">01</span>Describe the incident
                      </h2>
                      <span className="subtle">Use synthetic incident details</span>
                    </div>
                    <label className="sr-only" htmlFor="incident">
                      Incident description
                    </label>
                    <textarea
                      id="incident"
                      value={query}
                      onChange={(e) => {
                        clearAnalysis();
                        setQuery(e.target.value);
                      }}
                      minLength={8}
                      maxLength={2000}
                      placeholder="What failed? Include the component, error, and recent change."
                      required
                      disabled={busy}
                      readOnly={recordedDemo}
                    />
                    <div className="input-footer">
                      <label className="toggle">
                        <input
                          type="checkbox"
                          checked={useLlm}
                          onChange={(e) => {
                            clearAnalysis();
                            setUseLlm(e.target.checked);
                          }}
                          disabled={busy || recordedDemo}
                        />
                        Use configured local LLM
                      </label>
                      <button className="primary" disabled={busy || query.trim().length < 8}>
                        {busy ? 'Analyzing…' : 'Analyze incident'}
                        <ArrowRight size={17} />
                      </button>
                    </div>
                  </form>
                  <div className="examples">
                    <span>TRY A SCENARIO</span>
                    {samples.map((s) => (
                      <button
                        disabled={busy}
                        key={s.name}
                        onClick={() => {
                          setQuery(s.text);
                          void analyze(s.text);
                        }}
                      >
                        {s.name}
                        <ChevronRight size={13} />
                      </button>
                    ))}
                  </div>
                  <section className="panel answer-panel" aria-live="polite" aria-busy={busy}>
                    <div className="section-top">
                      <h2>
                        <span className="step">02</span>Review the evidence
                      </h2>
                      {result && (
                        <span className="mode">
                          {result.mode === 'local-llm'
                            ? 'LOCAL LLM'
                            : result.mode === 'extractive'
                              ? 'SOURCE EXTRACT'
                              : 'NEEDS CONTEXT'}
                        </span>
                      )}
                    </div>
                    {busy ? (
                      <div className="empty-state">
                        <Activity className="pulse" size={30} />
                        <h3>Searching runbooks…</h3>
                        <p>Classifying the incident and finding supporting passages.</p>
                      </div>
                    ) : !result ? (
                      <div className="empty-state">
                        <Search size={32} />
                        <h3>No analysis yet</h3>
                        <p>
                          Describe an incident or choose a scenario above.
                          <br />
                          Matching passages will appear here with their source lines.
                        </p>
                      </div>
                    ) : (
                      <>
                        <div className="result-heading">
                          <span
                            className={result.sources.length ? 'result-dot' : 'result-dot muted'}
                          />
                          <h3>
                            {result.sources.length
                              ? 'Suggested investigation'
                              : 'More context needed'}
                          </h3>
                          <span>
                            <Clock3 size={13} />
                            {result.duration_ms} ms
                          </span>
                        </div>
                        <div className="answer-text">{result.answer}</div>
                        {result.warning && <div className="inline-note">{result.warning}</div>}
                        <div className="source-list">
                          {result.sources.map((s, i) => (
                            <button
                              className="source-card"
                              key={s.id}
                              onClick={(event) => void openDocument(s.document, event.currentTarget, {
                                source: s, cited: result.citations.includes(s.id),
                              })}
                            >
                              <span className="source-number">
                                {String(i + 1).padStart(2, '0')}
                              </span>
                              <div>
                                <strong>{s.title}</strong>
                                <small>
                                  {s.section} · lines {s.start_line}–{s.end_line}
                                  {result.citations.includes(s.id) ? ' · cited in answer' : ''}
                                </small>
                                <span className="tags">
                                  {s.matched_terms.slice(0, 5).map((t) => (
                                    <em key={t}>{t}</em>
                                  ))}
                                </span>
                              </div>
                              <ChevronRight size={17} />
                            </button>
                          ))}
                        </div>
                        <div className="result-footer">
                          <ShieldCheck size={14} /> Investigation guidance only. Review before
                          acting.<span>{result.request_id}</span>
                        </div>
                      </>
                    )}
                  </section>
                </section>
                <aside className="inspector">
                  <div className="panel routing-panel">
                    <div className="tiny-label">MODEL INSPECTOR</div>
                    <h2>Why this route?</h2>
                    <p className="inspector-copy">
                      A lightweight classifier suggests where to start. Retrieval searches every
                      service area.
                    </p>
                    {result ? (
                      <>
                        <div className="route-label">{label(result.routing.category)}</div>
                        <div className="score-line">
                          <span>Top model score</span>
                          <strong>{percent(result.routing.score)}</strong>
                        </div>
                        {result.answerability && (
                          <div className="score-line">
                            <span>Evidence coverage</span>
                            <strong>
                              {result.answerability.coverage === null
                                ? 'No match'
                                : percent(result.answerability.coverage)}
                            </strong>
                          </div>
                        )}
                        <div className="distribution">
                          {result.routing.distribution.map((d) => (
                            <div key={d.category}>
                              <div>
                                <span>{label(d.category)}</span>
                                <small>{percent(d.score)}</small>
                              </div>
                              <span className="track">
                                <span style={{ width: percent(d.score) }} />
                              </span>
                            </div>
                          ))}
                        </div>
                        <h3 className="signal-title">Contributing terms</h3>
                        <div className="signal-tags">
                          {result.routing.signals.map((s) => (
                            <span key={s.term}>{s.term}</span>
                          ))}
                        </div>
                        <p className="fine-print">
                          Scores are uncalibrated model outputs, not a measure of real-world
                          accuracy. Evidence coverage is a lexical threshold, not proof that a
                          passage answers the question.
                        </p>
                      </>
                    ) : (
                      <div className="inspector-empty">
                        <GitBranch size={26} />
                        <p>
                          Routing signals appear
                          <br />
                          after an analysis.
                        </p>
                      </div>
                    )}
                  </div>
                  <div className="method-note">
                    <Check size={17} />
                    <div>
                      <strong>Coverage check before source text</strong>
                      <p>Low-coverage matches ask for context instead of showing a passage.</p>
                    </div>
                  </div>
                </aside>
              </div>
            </>
          )}
          {page === 'library' && (
            <>
              <div className="library-search">
                <Search size={18} />
                <input
                  aria-label="Filter runbooks"
                  placeholder="Filter runbooks…"
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                />
              </div>
              <div className="library-grid">
                {overview?.runbooks
                  .filter((r) => r.title.toLowerCase().includes(filter.toLowerCase()))
                  .map((r, i) => (
                    <button
                      className="panel library-card"
                      key={r.id}
                      onClick={(event) => void openDocument(r.id, event.currentTarget)}
                    >
                      <span className="tiny-label">RUNBOOK {String(i + 1).padStart(2, '0')}</span>
                      <FileText size={25} />
                      <h2>{r.title}</h2>
                      <span>
                        Read source <ArrowRight size={16} />
                      </span>
                    </button>
                  ))}
              </div>
            </>
          )}
          {page === 'evaluation' && (
            <>
              {evaluation ? (
                <>
                  <div className="metric-grid">
                    <Metric
                      title="Classifier macro F1"
                      value={evaluation.classifier.macro_f1.toFixed(3)}
                      note="Scenario-grouped cross-validation"
                    />
                    <Metric
                      title="Retrieval hit rate"
                      value={percent(evaluation.retrieval.hit_rate_at_4_chunks)}
                      note={`${evaluation.retrieval.positive_cases} positive smoke cases · top 4 chunks`}
                    />
                    <Metric
                      title="Negative abstention"
                      value={percent(evaluation.retrieval.negative_abstention_rate)}
                      note={`${evaluation.retrieval.negative_cases} out-of-scope smoke cases`}
                    />
                  </div>
                  <section className="panel eval-panel">
                    <h2>Evaluation method and limits</h2>
                    <p>
                      {evaluation.classifier.split}. Paraphrases stay together; preprocessing is
                      fitted only on each training fold.
                    </p>
                    <ul>
                      {evaluation.limitations.map((l) => (
                        <li key={l}>{l}</li>
                      ))}
                    </ul>
                    <code>python -m runbookops.evaluate</code>
                  </section>
                  <section className="panel eval-panel">
                    <h2>Misclassified incidents</h2>
                    {evaluation.classifier.errors.length ? (
                      evaluation.classifier.errors.map((e) => (
                        <div className="error-row" key={e.id}>
                          <p>{e.text}</p>
                          <span>
                            Expected: {e.expected} · Predicted: {e.predicted}
                          </span>
                        </div>
                      ))
                    ) : (
                      <p>
                        No errors in this small synthetic run. This does not establish real-world
                        reliability.
                      </p>
                    )}
                  </section>
                </>
              ) : (
                <div className="panel eval-panel">
                  Run the evaluation command to generate a report.
                </div>
              )}
            </>
          )}
          <footer className="page-footer">
            <span>Synthetic incidents and runbooks</span>
            <span>RunbookOps · local prototype</span>
          </footer>
        </div>
      </main>
      {openRunbook && (
        <div className="modal-backdrop" onClick={() => setOpenRunbook(null)}>
          <section
            ref={sourceDialogRef}
            className="document-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="source-dialog-title"
            tabIndex={-1}
            onClick={(e) => e.stopPropagation()}
          >
            <header>
              <span id="source-dialog-title">
                <BookOpen size={18} /> {openRunbook.id}.md
              </span>
              <button aria-label="Close source" onClick={() => setOpenRunbook(null)}>
                <X size={20} />
              </button>
            </header>
            {openRunbook.passage && (
              <p id="selected-passage" className="passage-label">
                {openRunbook.passage.cited ? 'Cited in answer' : 'Related passage (not cited)'}
                {' · Lines '}{openRunbook.passage.start}–{openRunbook.passage.end}
              </p>
            )}
            <div
              aria-describedby={openRunbook.passage ? 'selected-passage' : undefined}
              className="source-lines"
              role="region"
              aria-label="Runbook source text"
              tabIndex={0}
            >
              {openRunbook.lines.map((line, i) => (
                <div key={i} ref={openRunbook.passage?.start === i + 1 ? firstSelectedLine : undefined}
                     className={openRunbook.passage && i + 1 >= openRunbook.passage.start &&
                       i + 1 <= openRunbook.passage.end ? 'selected-line' : undefined}>
                  <span>{i + 1}</span>
                  <pre>{line || ' '}</pre>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
function Metric({ title, value, note }: { title: string; value: string; note: string }) {
  return (
    <div className="panel metric">
      <span className="tiny-label">{title}</span>
      <strong>{value}</strong>
      <p>{note}</p>
    </div>
  );
}
const root = window.document.getElementById('root');
if (root)
  createRoot(root).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>,
  );
