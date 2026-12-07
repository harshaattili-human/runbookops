"""Evaluate the published quantity probe with the question fixed within each pair."""
import json
from hashlib import sha256
from pathlib import Path

from . import information_answerability_v4, quantity_probe
from .information_dataset import ROOT

FIXTURE = 'data/diagnostics/configured-quantity-pairs.json'


def validate(pairs):
    if not isinstance(pairs, list) or not pairs:
        raise ValueError('Expected a nonempty list of evidence pairs')
    ids, queries = set(), set()
    for pair in pairs:
        if not isinstance(pair, dict) or set(pair) != {
            'id', 'query', 'supported', 'value', 'unsupported', 'contrast'
        } or not all(isinstance(s, str) and s.strip() for s in pair.values()):
            raise ValueError('Each pair needs two passages, a question, ID, value and contrast')
        query_key = ' '.join(pair['query'].casefold().split())
        if pair['id'] in ids or query_key in queries:
            raise ValueError('Repeated pair or question')
        if pair['supported'].strip() == pair['unsupported'].strip():
            raise ValueError('Expected distinct passages')
        if pair['value'] not in pair['supported']:
            raise ValueError('Expected value must quote the supported passage')
        ids.add(pair['id'])
        queries.add(query_key)


def decide(query, passage):
    # Each supplied body is already available for extraction. These are conditional
    # gate decisions, not runtime outputs; no ID, role or annotation enters here.
    dimension, literal = quantity_probe.inspect(query, passage)
    return {
        'allow_passage': True,
        'request_only': dimension is None,
        'quantity_gate': dimension is None or literal is not None,
    }, literal


def summarize(rows, policy):
    yes = sum(r['supported'][policy] for r in rows)
    no = sum(not r['unsupported'][policy] for r in rows)
    pairs = sum(r['supported'][policy] and not r['unsupported'][policy] for r in rows)
    return {'supported_allowed': yes, 'unsupported_withheld': no, 'both_decisions_correct': pairs}


def evaluate(root=ROOT):
    raw = (root / FIXTURE).read_bytes()
    pairs = json.loads(raw)
    validate(pairs)
    rows = []
    for pair in pairs:
        pos, pos_literal = decide(pair['query'], pair['supported'])
        neg, neg_literal = decide(pair['query'], pair['unsupported'])
        rows.append({'id': pair['id'], 'contrast': pair['contrast'], 'supported': pos, 'unsupported': neg,
                     'expected_value': pair['value'], 'supported_literal': pos_literal,
                     'unsupported_literal': neg_literal, 'exact_value_witness': pos_literal == pair['value']})
    return {
        'fixture': FIXTURE, 'fixture_sha256': sha256(raw).hexdigest(),
        'source_sha256': {m.__name__: sha256(Path(m.__file__).read_bytes()).hexdigest()
                          for m in (quantity_probe, information_answerability_v4)},
        'pairs': len(rows), 'holdout_queries_scored': 0,
        'policies': {policy: summarize(rows, policy) for policy in rows[0]['supported']},
        'supported_exact_value_witnesses': sum(r['exact_value_witness'] for r in rows),
        'rows': rows,
    }


if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
