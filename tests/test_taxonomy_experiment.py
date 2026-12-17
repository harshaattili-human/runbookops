from collections import Counter

from runbookops.taxonomy_experiment import evaluate_taxonomy


def test_taxonomy_candidate_uses_balanced_grouped_folds_without_changing_runtime():
    report = evaluate_taxonomy()
    assert report['status'].startswith('rejected')
    assert report['protocol']['runtime_changed'] is False
    assert set(report['protocol']['candidate_mapping']) == {'api-access', 'api-reliability'}
    assert all(len(scenarios) == 3 for scenarios in report['protocol']['candidate_mapping'].values())

    seen = set()
    for fold in report['folds']:
        train = set(fold['train_scenarios'])
        test = set(fold['test_scenarios'])
        assert not train & test
        assert not seen & test
        seen |= test
        assert fold['test_samples'] == 30
    assert len(seen) == report['dataset']['scenarios'] == 30

    candidate = report['candidate_taxonomy']
    assert candidate['labels'] == [
        'api-access', 'api-reliability', 'database', 'deployment', 'messaging', 'workflow'
    ]
    assert sum(sum(row) for row in candidate['confusion_matrix']) == report['dataset']['samples']
    expected_errors = Counter(error['expected'] for error in candidate['errors'])
    matrix_correct = sum(row[index] for index, row in enumerate(candidate['confusion_matrix']))
    assert sum(expected_errors.values()) == report['dataset']['samples'] - matrix_correct
