import json
import tempfile
import unittest
from pathlib import Path

from benchmark import benchmark
from evaluate import evaluate


class DatasetValidationTests(unittest.TestCase):
    def test_invalid_labels_stop_both_commands_before_image_processing(self):
        sample = dict(image='does_not_exist.png', size=[100, 100],
                      nodes=[dict(id=0, shape='oval', center=[50, 50])], edges=[])
        cases = [
            ({'samples': []}, 'chưa có ảnh'),
            ({'samples': [dict(sample, labeled=False)]}, 'chưa gán nhãn'),
            ({'samples': [dict(sample, edges=[[0, 9]])]}, 'Cạnh không hợp lệ'),
            ({'samples': [dict(sample, directed_edges=[[0, 9]])]}, 'Hướng cạnh không thuộc'),
        ]
        for command in (evaluate, benchmark):
            for data, message in cases:
                with self.subTest(command=command.__name__, message=message):
                    with tempfile.TemporaryDirectory() as folder:
                        root = Path(folder)
                        labels = root / 'labels.json'
                        labels.write_text(json.dumps(data), encoding='utf-8')
                        output = root / 'output'
                        with self.assertRaisesRegex(ValueError, message):
                            command(labels, output)
                        self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
