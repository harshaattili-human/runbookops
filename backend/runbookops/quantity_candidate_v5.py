"""Evaluate the fixed attributable-quantity candidate on v5."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import platform

from .evidence_metrics import evidence_supported_and_answered
from .information_dataset import ROOT, load_cases, validate_dataset
from .passage_validation import digest, summarize, verify_response
from .validation_pins import validation_pins


CONFIG = 'data/evaluation/attributed-quantity-candidate-v5.json'


def _verified_digest(path: Path, expected: str) -> None:
    if not path.is_file() or digest(path) != expected:
        raise ValueError(f'Published candidate or runtime changed: {path}')


def _mask(case: dict, response: dict, documents: dict) -> tuple[dict, dict, dict]:
    from .attributed_quantity import inspect

    verify_response(response, documents)
    baseline_answered = response['mode'] == 'extractive' and bool(response['answer'].strip())
    top = response['sources'][0]['document'] if response['sources'] else None
    evidence = (evidence_supported_and_answered(
        response, case['expected_document'], case['evidence'])
        if case['kind'] == 'supported' else False)
    decision = inspect(case['query'], response['answer'] if baseline_answered else '')
    candidate_answered = baseline_answered and (
        decision.dimension is None or decision.literal is not None)
    common = {**case, 'top_document': top}
    baseline = {**common, 'response': response, 'answered': baseline_answered,
                'expected_top_and_answered': baseline_answered and top == case['expected_document'],
                'evidence_supported_and_answered': evidence}
    candidate = {**common, 'answered': candidate_answered,
                 'expected_top_and_answered': candidate_answered and top == case['expected_document'],
                 'evidence_supported_and_answered': candidate_answered and evidence}
    candidate_decision = asdict(decision)
    candidate_decision['entity_tokens'] = list(decision.entity_tokens)
    candidate_decision['setting_tokens'] = list(decision.setting_tokens)
    candidate_decision['baseline_answered'] = baseline_answered
    candidate_decision['candidate_answered'] = candidate_answered
    return baseline, candidate, candidate_decision


def evaluate(root: Path = ROOT, *, split: str = 'validation', allow_holdout: bool = False) -> dict:
    if split not in {'validation', 'holdout'}:
        raise ValueError('Select validation or holdout')
    if split == 'holdout' and not allow_holdout:
        raise ValueError('Holdout scoring requires explicit opt-in after candidate publication')
    config_path = root / CONFIG
    config = json.loads(config_path.read_text(encoding='utf-8'))
    if config.get('schema_version') != 1:
        raise ValueError('Unknown candidate configuration')
    pins = validation_pins(config['sha256']) if split == 'validation' else config['sha256']
    for name, expected in pins.items():
        _verified_digest(root / name, expected)
    development = config['development']
    _verified_digest(root / development['fixture'], development['fixture_sha256'])
    _verified_digest(root / development['report'], development['report_sha256'])
    manifest, _ = validate_dataset(root, version='v5')
    cases = load_cases(root, split, version='v5', allow_holdout=allow_holdout)

    # Runtime imports happen after the split guard and all publication pins pass.
    from .service import TriageService
    service = TriageService(root / 'data')
    documents = service.snapshot.retriever.documents
    baseline_rows, candidate_rows, rows = [], [], []
    for case in cases:
        response = service.triage(case['query'], use_llm=False)
        baseline, candidate, decision = _mask(case, response, documents)
        baseline_rows.append(baseline)
        candidate_rows.append(candidate)
        rows.append({**case, 'response': response, 'candidate': decision})
    baseline = summarize(baseline_rows)
    candidate = summarize(candidate_rows)
    eligible = (
        candidate['unsupported_answered']['numerator']
        < baseline['unsupported_answered']['numerator']
        and candidate['supported_expected_top_and_answered']['numerator']
        >= baseline['supported_expected_top_and_answered']['numerator']
        and candidate['evidence_supported_and_answered']['numerator']
        >= baseline['evidence_supported_and_answered']['numerator'])
    return {
        'suite': f'information-{split}-v5',
        'status': ('validation regression; holdout previously exposed'
                   if split == 'validation'
                   else 'holdout exposed after first joint score; never tune on these cases'),
        'scored_at_utc': datetime.now(timezone.utc).isoformat(),
        'candidate_config': CONFIG,
        'candidate_config_sha256': digest(config_path),
        'checked_sha256': pins,
        'evaluator_sha256': digest(Path(__file__)),
        'frozen_inputs_sha256': manifest['sha256'],
        'environment': {
            'python': platform.python_version(),
            'platform': platform.platform(),
            'packages': {name: importlib.metadata.version(name) for name in (
                'scikit-learn', 'numpy', 'fastapi', 'httpx2')},
        },
        'provenance': manifest['provenance'],
        'baseline': baseline,
        'candidate_result': candidate,
        'numeric_adoption_criterion_met': eligible,
        'runtime_status': 'unchanged; application integration and regression checks are separate',
        'holdout_queries_scored': len(cases) if split == 'holdout' else 0,
        'cases': rows,
        'limitations': [
            'Ten same-author AI-assisted synthetic pairs per split; not independent or real-incident evidence.',
            'The relation rules and development examples were authored together.',
            'Lexical entity and setting overlap is not semantic entailment.',
            'The candidate can refuse worded, unitless, cross-sentence or unfamiliar forms.',
            'The candidate cannot repair a wrong passage or promote a baseline abstention.',
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split', choices=['validation', 'holdout'], default='validation')
    parser.add_argument('--allow-holdout', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output exists; evaluation receipts are never overwritten')
    report = evaluate(split=args.split, allow_holdout=args.allow_holdout)
    with args.output.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in (
        'suite', 'baseline', 'candidate_result', 'numeric_adoption_criterion_met',
        'holdout_queries_scored')}, indent=2))


if __name__ == '__main__':
    main()
