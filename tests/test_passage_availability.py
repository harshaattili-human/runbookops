import unittest

from runbookops.passage_availability import locate, trace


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
