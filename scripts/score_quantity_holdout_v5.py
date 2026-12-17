"""Check the published v5 comparison pin before the one joint held-out score."""
import argparse
import hashlib
import json
from pathlib import Path

from runbookops.quantity_candidate_v5 import evaluate

ROOT = Path(__file__).resolve().parents[1]
PIN = 'data/evaluation/attributed-quantity-holdout-v5.json'


def verify(root: Path) -> dict:
    pin = json.loads((root / PIN).read_text(encoding='utf-8'))
    if (pin['schema_version'] != 1 or pin['split'] != 'information-holdout-v5'
            or pin['receipt'] != 'reports/attributed-quantity-holdout-v5.json'):
        raise ValueError('Unexpected frozen comparison protocol')
    for name, expected in pin['sha256'].items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Published comparison input changed: {name}')
    return pin


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-first-score', action='store_true', required=True)
    parser.parse_args()
    pin = verify(ROOT)
    output = ROOT / pin['receipt']
    # Reserve the one receipt before inference, rather than risk scoring and then
    # discovering that a previous receipt exists. A failed attempt is visible.
    with output.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps({'status': 'score started; incomplete receipt'}) + '\n')
        stream.flush()
        report = evaluate(ROOT, split='holdout', allow_holdout=True)
        report['publication_pin'] = PIN
        report['publication_pin_sha256'] = hashlib.sha256((ROOT / PIN).read_bytes()).hexdigest()
        report['published_candidate_checkpoint'] = pin['candidate_checkpoint']
        stream.seek(0)
        stream.write(json.dumps(report, indent=2) + '\n')
        stream.truncate()
    print(json.dumps({key: report[key] for key in (
        'suite', 'baseline', 'candidate_result', 'numeric_adoption_criterion_met',
        'holdout_queries_scored')}, indent=2))


if __name__ == '__main__':
    main()
