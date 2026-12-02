"""Trace which returned card contains the annotated passage; no inference or selection."""

import argparse
import json
from pathlib import Path

from .information_dataset import ROOT
from .passage_probe import RECEIPT, RECEIPT_SHA256
from .passage_validation import digest, verify_response
from .evidence_metrics import evidence_supported_and_answered


def locate(row):
    """Rank is one-based in the saved response. Each card must cover the span alone."""
    document, evidence, response = row['expected_document'], row['evidence'], row['response']
    cited = evidence_supported_and_answered(response, document, evidence)
    hits = [rank for rank, source in enumerate(response['sources'], 1)
            if source['document'] == document and source['start_line'] <= evidence['start_line']
            and source['end_line'] >= evidence['end_line']]
    return {'id': row['id'], 'expected_document': document, 'annotation': evidence,
            'cited_coverage': cited, 'covering_card_ranks': hits,
            'returned': [{'rank': rank, 'id': s['id'], 'lines': [s['start_line'], s['end_line']],
                          'cited': s['id'] in response['citations']}
                         for rank, s in enumerate(response['sources'], 1)]}


def trace(root=ROOT):
    # The analysis describes the immutable receipt, not a rerun of the current service.
    if digest(root / RECEIPT) != RECEIPT_SHA256:
        raise ValueError('Validation baseline receipt changed')
    receipt = json.loads((root / RECEIPT).read_text())
    docs = {p.stem: p.read_text(encoding='utf-8') for p in (root / 'data/runbooks').glob('*.md')}
    cases = []
    for row in receipt['cases']:
        if row['kind'] == 'supported':
            verify_response(row['response'], docs)
            cases.append(locate(row))
    return {'receipt': RECEIPT, 'receipt_sha256': RECEIPT_SHA256,
            'split': 'information-validation-v5', 'supported_requests': len(cases),
            'cited_coverage': sum(c['cited_coverage'] for c in cases),
            'any_single_returned_card': sum(bool(c['covering_card_ranks']) for c in cases),
            'cases': cases, 'holdout_queries_scored': 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    output = parser.parse_args().output
    result = json.dumps(trace(), indent=2) + '\n'
    if output:
        with output.open('x', encoding='utf-8') as f:
            f.write(result)
    else:
        print(result, end='')


if __name__ == '__main__':
    main()
