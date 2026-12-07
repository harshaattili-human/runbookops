import json
import unittest

from runbookops.quantity_challenge import ROOT, evaluate, summarize, validate


class QuantityChallengeTest(unittest.TestCase):
    def test_pair_metric_requires_both_correct_on_the_same_question(self):
        def row(positive, negative):
            return {'supported': {'gate': positive}, 'unsupported': {'gate': negative}}

        same = summarize([row(True, False), row(False, True)], 'gate')
        different = summarize([row(True, True), row(False, False)], 'gate')
        self.assertEqual(same, {'supported_allowed': 1, 'unsupported_withheld': 1, 'both_decisions_correct': 1})
        self.assertEqual(different, {**same, 'both_decisions_correct': 0})

    def test_invalid_pairing_and_annotation_are_rejected(self):
        pair = dict(id='one', query='Which timeout?', supported='Timer: 24 ms.',
                    value='24 ms', unsupported='Buffer: 24 MiB.', contrast='wrong units')
        for invalid in ([], [pair, {**pair, 'id': 'two', 'query': ' WHICH  TIMEOUT? '}],
                        [pair, {**pair, 'query': 'What timeout?'}], [{**pair, 'value': '99 ms'}],
                        [{**pair, 'supported': pair['unsupported']}], [{**pair, 'contrast': None}]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate(invalid)

    def test_report_replays_and_exposes_wrong_witness_on_an_allowed_passage(self):
        report = evaluate()
        self.assertEqual(report, json.loads((ROOT / 'reports/configured-quantity-challenge.json').read_bytes()))
        row = next(r for r in report['rows'] if r['id'] == 'caller')
        self.assertTrue(row['supported']['quantity_gate'])
        self.assertEqual(row['supported_literal'], '40 ms')
        self.assertEqual(row['expected_value'], '85 ms')
        self.assertFalse(row['exact_value_witness'])
