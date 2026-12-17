import json
import unittest

from runbookops.attributed_quantity import REPORT, ROOT, evaluate, inspect


class AttributedQuantityTest(unittest.TestCase):
    def test_same_units_require_requested_entity_and_setting(self):
        query = 'Report the configured read timeout on the catalog client.'
        accepted = inspect(query, 'The catalog client sets its read timeout to 2 seconds.')
        wrong_entity = inspect(query, 'The inventory client sets its read timeout to 2 seconds.')
        wrong_setting = inspect(query, 'The catalog client sets its request timeout to 2 seconds.')
        self.assertEqual(accepted.literal, '2 seconds')
        self.assertIsNone(wrong_entity.literal)
        self.assertIsNone(wrong_setting.literal)

    def test_inapplicable_and_observed_values_are_not_evidence(self):
        query = 'State the configured memory limit for the renderer.'
        for passage in (
            'A sample renderer profile specifies a memory limit of 2 GiB.',
            'The renderer used 2 GiB during capture.',
            'The active renderer profile rules out a memory limit of 2 GiB.',
        ):
            self.assertIsNone(inspect(query, passage).literal)

    def test_non_quantity_request_is_unchanged(self):
        decision = inspect('How do I restart the renderer?',
                           'The renderer is configured with a memory limit of 2 GiB.')
        self.assertIsNone(decision.dimension)

    def test_development_report_is_reproducible(self):
        self.assertEqual(evaluate(), json.loads((ROOT / REPORT).read_bytes()))

    def test_exposed_challenge_preserves_worded_value_failure(self):
        rows = json.loads((ROOT / 'data/diagnostics/configured-quantity-pairs.json').read_bytes())
        supported, unsupported, correct = 0, 0, 0
        for row in rows:
            allowed = inspect(row['query'], row['supported']).literal
            withheld = inspect(row['query'], row['unsupported']).literal is None
            value_matches = allowed is not None and allowed.lower() == row['value'].lower()
            supported += value_matches
            unsupported += withheld
            correct += value_matches and withheld
        self.assertEqual((supported, unsupported, correct), (7, 8, 7))


if __name__ == '__main__':
    unittest.main()
