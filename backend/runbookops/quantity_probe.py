"""Validation-only test of a necessary evidence condition for configured quantities."""
import json
import re
from hashlib import sha256
from pathlib import Path

from .information_answerability_v4 import request_clause
from .information_dataset import ROOT
from .passage_probe import RECEIPT, RECEIPT_SHA256
from .passage_validation import summarize, verify_response

# Deliberately narrow: an explicit request for a setting, not an incident narrative
# mentioning one. No label, document ID or annotated line enters the decision.
TARGET = re.compile(
    r'^(?:give|provide|return|show|state|report|what is)\s+(?:me\s+)?(?:the\s+)?'
    r'(?:(?:actual|current|configured|connection|connect|read|request|jvm|container)\s+)*'
    r'(?P<target>timeout|memory limit|heap limit)\b')
SETTING = re.compile(r'\b(?:configured|set to|current|actual)\b')
NUMBER = r'(?<![\w.])\d+(?:\.\d+)?\s*'
UNITS = {
    'duration': re.compile(NUMBER + r'(?:ms|s|sec|secs|milliseconds?|seconds?|minutes?)\b', re.I),
    'memory': re.compile(NUMBER + r'(?:[kmgt]i?b|bytes?|(?:kibi|mebi|gibi|tebi)bytes?|megabytes?|gigabytes?)\b', re.I),
}


def inspect(query, cited_body):
    clause = request_clause(query)
    match = TARGET.match(clause)
    if not match or not SETTING.search(clause):
        return None, None
    dimension = 'duration' if match['target'] == 'timeout' else 'memory'
    literal = UNITS[dimension].search(cited_body)
    return dimension, literal.group() if literal else None


def masked(row, answered):
    return {**row, 'answered': answered,
            'expected_top_and_answered': answered and row['expected_top_and_answered'],
            'evidence_supported_and_answered': answered and row['evidence_supported_and_answered']}


def evaluate(root=ROOT):
    raw = (root / RECEIPT).read_bytes()
    if sha256(raw).hexdigest() != RECEIPT_SHA256:
        raise ValueError('Frozen validation receipt changed')
    baseline = json.loads(raw)
    documents = {p.stem: p.read_text(encoding='utf-8') for p in (root / 'data/runbooks').glob('*.md')}
    controls, candidates, decisions = [], [], []
    for row in baseline['cases']:
        response = row['response']
        verify_response(response, documents)
        answered = response['mode'] == 'extractive'
        # Never treat a refusal message as evidence or re-open a baseline abstention.
        dimension, literal = inspect(row['query'], response['answer'] if answered else '')
        control = answered and dimension is None
        candidate = answered and (dimension is None or literal is not None)
        controls.append(masked(row, control))
        candidates.append(masked(row, candidate))
        decisions.append({'id': row['id'], 'pair': row['pair_id'], 'kind': row['kind'],
                          'dimension': dimension, 'literal': literal, 'baseline': answered,
                          'request_only': control, 'with_evidence': candidate})
    return {'split': baseline['suite'], 'baseline_receipt': RECEIPT,
            'receipt_sha256': RECEIPT_SHA256, 'probe_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
            'baseline': summarize(baseline['cases']), 'request_only': summarize(controls),
            'with_evidence': summarize(candidates), 'decisions': decisions, 'holdout_queries_scored': 0}


if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
