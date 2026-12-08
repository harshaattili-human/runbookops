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


def verified_supported_rows(root):
    # The analysis describes the immutable receipt, not a rerun of the current service.
    if digest(root / RECEIPT) != RECEIPT_SHA256:
        raise ValueError('Validation baseline receipt changed')
    receipt = json.loads((root / RECEIPT).read_text())
    docs = {p.stem: p.read_text(encoding='utf-8') for p in (root / 'data/runbooks').glob('*.md')}
    rows = [row for row in receipt['cases'] if row['kind'] == 'supported']
    for row in rows:
        verify_response(row['response'], docs)
    return rows


def trace(root=ROOT):
    cases = [locate(row) for row in verified_supported_rows(root)]
    return {'receipt': RECEIPT, 'receipt_sha256': RECEIPT_SHA256,
            'split': 'information-validation-v5', 'supported_requests': len(cases),
            'cited_coverage': sum(c['cited_coverage'] for c in cases),
            'any_single_returned_card': sum(bool(c['covering_card_ranks']) for c in cases),
            'cases': cases, 'holdout_queries_scored': 0}


def describe_case(rows, document):
    """Show what the recorded answer actually cited before revealing the annotation."""
    matches = [row for row in rows if row['expected_document'] == document]
    if len(matches) != 1:
        choices = ', '.join(sorted(row['expected_document'] for row in rows))
        raise ValueError(f'Choose a supported case by document: {choices}')
    row, = matches
    response = row['response']
    observation = locate(row)
    lines = ['Recorded extractive response | synthetic v5 validation | ' + row['id'],
             '', 'Question: ' + row['query'], '', 'Returned answer: ' + response['answer'],
             '', 'Cards in the order returned:']
    for rank, source in enumerate(response['sources'], 1):
        role = 'cited' if source['id'] in response['citations'] else 'not cited'
        lines.append(f"  {rank}. {source['document']}.md:{source['start_line']}-{source['end_line']} "
                     f"({source['section']}; {role})")
    evidence = row['evidence']
    ranks = ', '.join(map(str, observation['covering_card_ranks'])) or 'none'
    lines.extend(['', f"Validation annotation: {document}.md:{evidence['start_line']}-{evidence['end_line']}",
                  evidence['quote'], f"Cards covering the full annotation: {ranks}",
                  'Cited passage covers the annotation: ' + ('yes' if observation['cited_coverage'] else 'no')])
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--output', type=Path)
    mode.add_argument('--case', metavar='DOCUMENT', help='Read one recorded supported case in plain text')
    args = parser.parse_args()
    if args.case is not None:
        try:
            print(describe_case(verified_supported_rows(ROOT), args.case))
        except ValueError as error:
            parser.error(str(error))
        return
    output = args.output
    result = json.dumps(trace(), indent=2) + '\n'
    if output:
        with output.open('x', encoding='utf-8') as f:
            f.write(result)
    else:
        print(result, end='')


if __name__ == '__main__':
    main()
