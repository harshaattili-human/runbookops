import unittest

from runbookops.passage_availability import ROOT, describe_case, locate, trace, verified_supported_rows


class PassageAvailabilityTest(unittest.TestCase):
    def test_only_a_complete_span_in_one_matching_card_counts_as_available(self):
        row = {'id': 'fixture', 'expected_document': 'a', 'evidence': {'start_line': 5, 'end_line': 7},
               'response': {'mode': 'extractive', 'answer': 'body', 'citations': ['a1'], 'sources': [
                   {'id': id_, 'document': doc, 'start_line': left, 'end_line': right}
                   for id_, doc, left, right in [('a1', 'a', 4, 6), ('other', 'b', 1, 10),
                                                  ('a2', 'a', 7, 8), ('full', 'a', 5, 7)]]}}
        result = locate(row)
        self.assertFalse(result['cited_coverage'])
        self.assertEqual(result['covering_card_ranks'], [4])
        row['response']['sources'].pop()
        self.assertFalse(locate(row)['covering_card_ranks'])

    def test_checked_in_trace_reproduces_from_pinned_validation_receipt(self):
        import json
        from runbookops.information_dataset import ROOT
        self.assertEqual(trace(), json.loads(
            (ROOT / 'reports/passage-availability-validation-v5.json').read_text()))

    def test_case_reader_distinguishes_a_related_card_from_missing_evidence(self):
        rows = verified_supported_rows(ROOT)
        later = describe_case(rows, 'database-pool')
        self.assertIn('Verification; cited', later)
        self.assertIn('Review before mitigation; not cited', later)
        self.assertIn('Cards covering the full annotation: 2', later)
        missing = describe_case(rows, 'pod-startup')
        self.assertIn('Cards covering the full annotation: none', missing)
        for case in (later, missing):
            self.assertIn('Cited passage covers the annotation: no', case)
        with self.assertRaisesRegex(ValueError, 'Choose a supported case'):
            describe_case(rows, 'unknown')
