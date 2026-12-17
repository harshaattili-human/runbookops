import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from runbookops.quantity_candidate_v5 import evaluate


class QuantityCandidateV5Test(unittest.TestCase):
    def test_holdout_guard_runs_before_any_file_read(self):
        with patch.object(Path, 'read_text') as read:
            with self.assertRaisesRegex(ValueError, 'explicit opt-in'):
                evaluate(split='holdout')
            read.assert_not_called()

    def test_changed_publication_pin_fails_before_dataset_or_service(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / 'data/evaluation/attributed-quantity-candidate-v5.json'
            config.parent.mkdir(parents=True)
            config.write_text(json.dumps({
                'schema_version': 1,
                'sha256': {'missing.py': '0' * 64},
                'development': {
                    'fixture': 'missing.json', 'fixture_sha256': '0' * 64,
                    'report': 'missing-report.json', 'report_sha256': '0' * 64,
                },
            }))
            with patch('runbookops.quantity_candidate_v5.validate_dataset') as validate:
                with self.assertRaisesRegex(ValueError, 'changed'):
                    evaluate(root)
                validate.assert_not_called()


if __name__ == '__main__':
    unittest.main()
