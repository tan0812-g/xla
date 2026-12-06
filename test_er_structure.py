import json
import unittest
from pathlib import Path

from evaluate import score
from image_io import read_image
from main import extract_graph


class ERStructureTests(unittest.TestCase):
    def test_basic_er_filter_preserves_labeled_entities_and_links(self):
        folder = Path(__file__).parent / 'datasets/external_test'
        truth = json.loads((folder / 'er_simple_labels.json').read_text(encoding='utf-8'))['samples'][0]
        image = read_image(folder / truth['image'])
        _, nodes, graph, _ = extract_graph(image, er=True, er_basic_structure=True)
        self.assertTrue(score(nodes, graph.edges(), truth, min(truth['size']) * .02)['exact'])
        self.assertEqual(graph.graph['er_rejected_edges'], [])


if __name__ == '__main__':
    unittest.main()
