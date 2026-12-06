import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from evaluate import evaluate, validate_sample
from prepare_dataset import prepare_dataset


class PrepareDatasetTests(unittest.TestCase):
    def test_unlabeled_refused_and_existing_labels_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            cv2.imwrite(str(folder / 'ảnh mới.png'), np.full((100, 160, 3), 255, np.uint8))
            labels, data = prepare_dataset(folder)
            self.assertEqual(data['samples'][0]['size'], [160, 100])
            self.assertFalse(data['samples'][0]['labeled'])
            with self.assertRaisesRegex(ValueError, 'chưa gán nhãn'):
                evaluate(labels, folder / 'evaluation')
            data['samples'][0]['labeled'] = True
            data['samples'][0]['nodes'] = [{'id': 0, 'shape': 'oval', 'center': [80, 50]}]
            labels.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            _, again = prepare_dataset(folder)
            self.assertEqual(again['samples'], data['samples'])
            self.assertEqual(len(again['samples']), 1)

    def test_invalid_edges_rejected(self):
        sample = {'image': 'x.png', 'size': [100, 100],
                  'nodes': [{'id': 0, 'shape': 'oval', 'center': [30, 30]}],
                  'edges': [[0, 9]]}
        with self.assertRaisesRegex(ValueError, 'Cạnh không hợp lệ'):
            validate_sample(sample)


if __name__ == '__main__':
    unittest.main()
