"""Evaluate an API taxonomy split without changing the runtime classifier."""

import hashlib
import json
from pathlib import Path
import platform

import numpy as np
import sklearn
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold

from .classifier import make_pipeline
ROOT = Path(__file__).resolve().parents[2]


ACCESS_SCENARIOS = {
    'api-security-expiry',
    'api-security-audience',
    'api-security-permissions',
}
RELIABILITY_SCENARIOS = {
    'api-security-rotation',
    'api-security-timeouts',
    'api-security-circuit',
}


def candidate_category(row: dict) -> str:
    if row['scenario'] in ACCESS_SCENARIOS:
        return 'api-access'
    if row['scenario'] in RELIABILITY_SCENARIOS:
        return 'api-reliability'
    return row['category']


def _metrics(expected: np.ndarray, predicted: np.ndarray) -> dict:
    labels = sorted(set(expected))
    return {
        'labels': labels,
        'macro_f1': float(f1_score(expected, predicted, average='macro')),
        'confusion_matrix': confusion_matrix(expected, predicted, labels=labels).tolist(),
        'per_class': classification_report(expected, predicted, output_dict=True, zero_division=0),
    }


def evaluate_taxonomy(root: Path = ROOT) -> dict:
    raw = (root / 'data/incidents.json').read_bytes()
    rows = json.loads(raw)
    texts = np.array([row['text'] for row in rows])
    original = np.array([row['category'] for row in rows])
    candidate = np.array([candidate_category(row) for row in rows])
    groups = np.array([row['scenario'] for row in rows])
    original_predictions = np.empty(len(rows), dtype=object)
    candidate_predictions = np.empty(len(rows), dtype=object)
    folds = []

    # Candidate labels select the folds so every new class contributes one whole
    # scenario (three paraphrases) to each test partition. Both taxonomies then use
    # those exact row indices.
    splitter = StratifiedGroupKFold(3, shuffle=True, random_state=42)
    for index, (train, test) in enumerate(splitter.split(texts, candidate, groups), start=1):
        assert not set(groups[train]) & set(groups[test])
        original_model = make_pipeline().fit(texts[train].tolist(), original[train])
        candidate_model = make_pipeline().fit(texts[train].tolist(), candidate[train])
        original_predictions[test] = original_model.predict(texts[test].tolist())
        candidate_predictions[test] = candidate_model.predict(texts[test].tolist())
        folds.append({
            'fold': index,
            'train_scenarios': sorted(set(groups[train])),
            'test_scenarios': sorted(set(groups[test])),
            'train_samples': len(train),
            'test_samples': len(test),
        })

    errors = [
        {'id': row['id'], 'scenario': row['scenario'], 'text': row['text'],
         'expected': str(expected), 'predicted': str(predicted)}
        for row, expected, predicted in zip(rows, candidate, candidate_predictions)
        if expected != predicted
    ]
    return {
        'status': 'rejected; runtime taxonomy unchanged',
        'dataset': {
            'kind': 'synthetic, AI-assisted, illustrative only',
            'samples': len(rows),
            'scenarios': len(set(groups)),
            'sha256': hashlib.sha256(raw).hexdigest(),
        },
        'environment': {'python': platform.python_version(), 'scikit_learn': sklearn.__version__},
        'protocol': {
            'split': '3-fold stratified scenario-grouped cross-validation',
            'same_rows_and_candidate_selected_folds': True,
            'candidate_mapping': {
                'api-access': sorted(ACCESS_SCENARIOS),
                'api-reliability': sorted(RELIABILITY_SCENARIOS),
            },
            'runtime_changed': False,
        },
        'original_taxonomy': _metrics(original, original_predictions),
        'candidate_taxonomy': {**_metrics(candidate, candidate_predictions), 'errors': errors},
        'folds': folds,
        'decision': (
            'Reject the split for runtime use: the existing sparse training data does not '
            'generalize the new API reliability class across held-out scenario groups.'
        ),
        'limitations': [
            'The same authored synthetic descriptions are reused; this is not a fresh holdout.',
            'The candidate folds each contain one scenario per new API class, so results are sensitive to three scenario families.',
            'Forced-label macro F1 does not measure abstention, retrieval or end-to-end answerability.',
            'No new incidents were authored and no production or employer data was used.',
        ],
    }


if __name__ == '__main__':
    report = evaluate_taxonomy()
    destination = ROOT / 'reports/taxonomy-split-2026-12-17.json'
    destination.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({
        'status': report['status'],
        'original_macro_f1': report['original_taxonomy']['macro_f1'],
        'candidate_macro_f1': report['candidate_taxonomy']['macro_f1'],
        'api_reliability_f1': report['candidate_taxonomy']['per_class']['api-reliability']['f1-score'],
    }, indent=2))
