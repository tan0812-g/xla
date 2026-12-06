"""Regression checks on handwritten diagrams beyond the main phone photo."""
import json
import unittest
from pathlib import Path

from evaluate import score, score_directions
from image_io import read_image
from main import extract_graph, extract_graph_selected


class HanddrawnValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(__file__).parent/'datasets/handdrawn_validation'
        samples = json.loads((cls.folder/'labels.json').read_text(encoding='utf-8'))['samples']
        cls.samples = {sample['image']: sample for sample in samples}

    def recognize(self, name, **options):
        sample = self.samples[name]
        image = read_image(self.folder/name)
        _, nodes, graph, edges = extract_graph(image, uml=True, **options)
        tolerance = min(sample['size'])*.02
        return (score(nodes, graph.edges(), sample, tolerance),
                score_directions(nodes, edges, sample, tolerance))

    def test_independent_lamp_flowchart(self):
        structure, directions = self.recognize('lamp_flowchart.jpeg', hybrid_strokes=True)
        self.assertTrue(structure['exact'])
        self.assertGreaterEqual(directions['correct_directions'], 4)
        self.assertEqual(directions['wrong_directions'], 0)

    def test_loop_development_topology_and_most_shapes(self):
        result, directions = self.recognize('loop_flowchart.jpeg', adaptive=True, close_gaps=True)
        self.assertEqual(result['matched_nodes'], 11)
        self.assertEqual(result['correct_edges'], 11)
        self.assertEqual(result['predicted_edges'], 11)
        self.assertGreaterEqual(result['correct_types'], 10)
        self.assertGreaterEqual(directions['correct_directions'], 9)
        self.assertEqual(directions['wrong_directions'], 0)

    def test_auto_preprocessing_selects_from_image_graph_only(self):
        for name, selected in [('lamp_flowchart.jpeg', 'otsu'),
                               ('loop_flowchart.jpeg', 'adaptive_close_gaps')]:
            with self.subTest(image=name):
                sample = self.samples[name]
                image = read_image(self.folder/name)
                _, nodes, graph, _, info = extract_graph_selected(
                    image, uml=True, hybrid_strokes=True, auto_preprocess=True)
                measured = score(nodes, graph.edges(), sample, min(sample['size'])*.02)
                self.assertEqual(info['selected'], selected)
                self.assertEqual(measured['matched_nodes'], len(sample['nodes']))
                self.assertEqual(measured['correct_edges'], len(sample['edges']))


if __name__ == '__main__':
    unittest.main()
