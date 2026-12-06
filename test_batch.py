import tempfile
import unittest
from pathlib import Path
import cv2
from batch import process_folder
from generate_decision_sample import decision_image


class BatchTests(unittest.TestCase):
    def test_error_isolated_and_repeated_run_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            source=root/'input'
            source.mkdir()
            # An empty file is deliberately not a decodable image.
            (source/'broken.png').touch()
            cv2.imwrite(str(source/'valid.png'),decision_image())
            output,report=process_folder(source,root/'output')
            self.assertEqual((report['succeeded'],report['failed']),(1,1))
            valid=next(r for r in report['results'] if r['status']=='ok')
            self.assertEqual((valid['node_count'],valid['edge_count']),(4,3))
            self.assertGreaterEqual(valid['total_ms'],valid['processing_ms'])
            self.assertEqual(next(r for r in report['results'] if r['status']=='error')['processing_ms'],'')
            self.assertTrue((Path(valid['output'])/'graph.png').exists())
            self.assertTrue((output/'summary.csv').exists())
            html=(output/'index.html').read_text(encoding='utf-8')
            self.assertIn('valid.png</a>',html)
            self.assertIn('broken.png',html)
            self.assertNotIn('broken.png</a>',html)
            old=(output/'summary.json').read_bytes()
            second,_=process_folder(source,root/'output')
            self.assertNotEqual(second,output)
            self.assertEqual((output/'summary.json').read_bytes(),old)

    def test_empty_input(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError,'Không tìm thấy ảnh'):
                process_folder(Path(temp),Path(temp)/'output')

if __name__ == '__main__':
    unittest.main()
