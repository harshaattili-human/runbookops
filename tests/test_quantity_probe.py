import json
import tempfile
import unittest
from pathlib import Path

from runbookops.quantity_probe import ROOT, RECEIPT, evaluate, inspect


class QuantityProbeTest(unittest.TestCase):
    def test_same_request_different_evidence(self):
        query = 'Report the configured read timeout.'
        for passage, literal in [
                ('Inspect the read timeout; a 504 may indicate a downstream timeout.', None),
                ('The worker has 32 MiB of memory.', None),
                ('The configured read timeout is 0.5 seconds.', '0.5 seconds'),
                # Known false acceptance: dimension alone cannot bind a named setting.
                ('The write timeout is 90 ms; inspect the read timeout.', '90 ms')]:
            with self.subTest(passage=passage):
                self.assertEqual(inspect(query, passage), ('duration', literal))

    def test_memory_units_and_request_scope(self):
        query = 'Show the configured heap limit.'
        self.assertEqual(inspect(query, 'Heap limit: 128 MiB.'), ('memory', '128 MiB'))
        self.assertEqual(inspect(query, 'A 128 ms pause was observed.'), ('memory', None))
        for description in ['The configured heap limit was reached.',
                            'Show the configured heap limit. Which logs should I inspect?',
                            'Which memory limit should we compare with the configured value?']:
            self.assertEqual(inspect(description, ''), (None, None))

    def test_replay_preserves_refusals_and_matches_receipt(self):
        report = evaluate()
        self.assertEqual(report, json.loads((ROOT / 'reports/quantity-evidence-validation-v5.json').read_bytes()))
        for row in report['decisions']:
            if not row['baseline']:
                self.assertFalse(row['with_evidence'])
                self.assertFalse(row['request_only'])

    def test_changed_baseline_fails_before_scoring(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / RECEIPT
            p.parent.mkdir(parents=True)
            p.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'receipt changed'):
                evaluate(root)
