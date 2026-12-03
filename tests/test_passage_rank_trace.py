import json
import unittest

from runbookops.information_dataset import ROOT
from runbookops.passage_probe import RECEIPT
from runbookops.passage_rank_trace import explain, trace
from runbookops.retrieval import Retriever


class PassageRankTraceTest(unittest.TestCase):
    def test_complete_replay_matches_recorded_trace(self):
        expected = json.loads((ROOT / 'reports/passage-rank-trace-validation-v5.json').read_text())
        self.assertEqual(trace(), expected)

    def test_rejects_changed_returned_order_even_when_the_same_cards_remain(self):
        rows = json.loads((ROOT / RECEIPT).read_text())['cases']
        row = next(r for r in rows if r['kind'] == 'supported' and len(r['response']['sources']) > 1)
        row['response']['sources'].reverse()
        with self.assertRaisesRegex(ValueError, 'Replayed ranking differs'):
            explain(row, Retriever(ROOT / 'data/runbooks'))
