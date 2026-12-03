"""Locate supported v5 validation evidence before and after retrieval cutoffs."""
import json
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

from . import retrieval
from .information_dataset import ROOT
from .passage_probe import RECEIPT, RECEIPT_SHA256
from .passage_validation import verify_response


def explain(row, index):
    # Re-run the *unchanged* search. Annotations enter only after both searches.
    query = row['query']
    returned = index.search(query)
    eligible = index.search(query, limit=len(index.chunks))
    if returned != row['response']['sources'] or eligible[:len(returned)] != returned:
        raise ValueError('Replayed ranking differs from the recorded response: ' + row['id'])
    verify_response(row['response'], index.documents)
    span = row['evidence']
    covering = [(i, chunk) for i, chunk in enumerate(index.chunks)
                if chunk.document == row['expected_document'] and
                chunk.start_line <= span['start_line'] <= span['end_line'] <= chunk.end_line]
    if len(covering) != 1:
        raise ValueError('Expected one indexed section containing the annotation: ' + row['id'])
    i, chunk = covering[0]
    terms = sorted(set(retrieval.tokens(query)).intersection(index.bags[i]))
    cosine = float((index.matrix[i] @ index.vectorizer.transform([query]).T).toarray().item())
    rank = next((n for n, source in enumerate(eligible, 1) if source['id'] == chunk.id), None)
    failures = []
    if len(terms) < 2:
        failures.append('fewer_than_two_matching_terms')
    if cosine < index.minimum_cosine:
        failures.append('below_cosine_floor')
    if bool(failures) != (rank is None):
        raise ValueError('Eligibility explanation differs from the actual search result')
    if rank is None:
        stage = 'ineligible'
    elif rank > len(returned):
        stage = 'outside_return_limit'
    else:
        stage = 'cited' if chunk.id in row['response']['citations'] else 'returned_uncited'
    return {'id': row['id'], 'annotated_chunk': chunk.id, 'eligible_rank': rank,
            'eligible_count': len(eligible), 'returned_count': len(returned),
            'matching_terms': terms, 'cosine': round(cosine, 6), 'failed_checks': failures,
            'stage': stage}


def trace(root=ROOT):
    raw = (root / RECEIPT).read_bytes()
    if sha256(raw).hexdigest() != RECEIPT_SHA256:
        raise ValueError('Baseline receipt changed')
    receipt = json.loads(raw)
    code_hash = sha256(Path(retrieval.__file__).read_bytes()).hexdigest()
    if code_hash != receipt['baseline']['sha256']['backend/runbookops/retrieval.py']:
        raise ValueError('Retriever differs from the frozen baseline')
    packages = {p: version(p) for p in ('numpy', 'scikit-learn')}
    if any(v != receipt['environment']['packages'][p] for p, v in packages.items()):
        raise ValueError('Install the baseline retrieval dependencies before replay')
    files = sorted((root / 'data/runbooks').glob('*.md'))
    pinned = {p: h for p, h in receipt['frozen_inputs_sha256'].items() if p.startswith('data/runbooks/')}
    if {p.relative_to(root).as_posix() for p in files} != set(pinned):
        raise ValueError('Runbook inventory differs from the frozen baseline')
    docs = {}
    for p in files:
        data = p.read_bytes()
        if sha256(data).hexdigest() != pinned[p.relative_to(root).as_posix()]:
            raise ValueError('Runbook differs from the frozen baseline: ' + p.name)
        docs[p.stem] = data.decode('utf-8')
    index = retrieval.Retriever(documents=docs)
    rows = [explain(row, index) for row in receipt['cases'] if row['kind'] == 'supported']
    return {'receipt_sha256': RECEIPT_SHA256, 'retrieval_sha256': code_hash, 'packages': packages,
            'split': 'information-validation-v5', 'ranking': 'hybrid',
            'minimum_cosine': index.minimum_cosine, 'indexed_chunks': len(index.chunks),
            'supported_requests': len(rows), 'stages': dict(Counter(r['stage'] for r in rows)),
            'cases': rows, 'holdout_queries_scored': 0}


if __name__ == '__main__':
    print(json.dumps(trace(), indent=2))
