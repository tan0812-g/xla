import tempfile
import unittest
from pathlib import Path

from try_new_image import compare_image, suggest_review_first


ROOT = Path(__file__).parent


class NewImageComparisonTests(unittest.TestCase):
    def test_open_stroke_phone_trial_preserves_separate_results(self):
        source = ROOT / 'datasets' / 'dashed_phone_validation' / 'raw' / 'clear.png'
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp) / 'trials'
            first, report = compare_image(source, parent,
                                          modes=['standard', 'open_strokes'])
            self.assertEqual([row['mode'] for row in report['results']],
                             ['standard', 'open_strokes'])
            open_row = report['results'][1]
            self.assertEqual(open_row['status'], 'ok')
            self.assertEqual((open_row['node_count'], open_row['edge_count']), (5,4))
            self.assertEqual(report['review_first'], 'open_strokes')
            self.assertTrue((first / 'open_strokes' / 'directed_connections.png').exists())
            self.assertTrue((first / 'index.html').exists())
            self.assertIn('không chứng minh độ chính xác',
                          (first / 'index.html').read_text(encoding='utf-8'))
            old = (first / 'comparison.json').read_bytes()
            second, _ = compare_image(source, parent, modes=['open_strokes'])
            self.assertNotEqual(first, second)
            self.assertEqual(old, (first / 'comparison.json').read_bytes())

    def test_invalid_crop_stops_before_output(self):
        source = ROOT / 'datasets' / 'dashed_phone_validation' / 'raw' / 'clear.png'
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp) / 'trials'
            with self.assertRaises(ValueError):
                compare_image(source, parent, modes=['open_strokes'],
                              crop=(99999,0,10,10))
            self.assertFalse(parent.exists())

    def test_tied_plausible_modes_require_review(self):
        row = dict(status='ok', connected=True, node_count=5, edge_count=4,
                   flow_complete=True, flow_status='passes_simple_rules',
                   possibly_blurred=False, page_rectified=True)
        chosen, reason = suggest_review_first([dict(row,mode='standard'),
                                               dict(row,mode='open_strokes')])
        self.assertIsNone(chosen)
        self.assertIn('xem từng ảnh', reason)


if __name__ == '__main__':
    unittest.main()
