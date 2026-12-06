import json
import tempfile
import unittest
from pathlib import Path
import cv2
import networkx as nx
import numpy as np

from image_io import read_image
from open_strokes import trace_open_stroke_edges
from main import extract_graph, run
from evaluate import evaluate, score
from photo import prepare_photo


ROOT = Path(__file__).parent / 'datasets' / 'user_flowcharts'


class OpenStrokeWorkflowTests(unittest.TestCase):
    def test_elbow_from_right_symbol_into_left_symbol_top(self):
        ink=np.zeros((300,400),np.uint8)
        # Decision on the right feeds an action down and to its left.
        cv2.line(ink,(240,60),(65,60),255,2)
        cv2.line(ink,(65,60),(65,190),255,2)
        nodes=[{'id':'action','shape':'rectangle','bbox':[30,190,80,50],
                'center':[70,215]},
               {'id':'decision','shape':'diamond','bbox':[240,30,70,50],
                'center':[275,55]}]
        traced=trace_open_stroke_edges(nodes,ink,nx.complete_graph(['action','decision']))
        self.assertTrue(traced.has_edge('decision','action'))

    def test_assisted_sketch_recovers_labeled_topology(self):
        image = read_image(ROOT / 'images-2.png')
        hints = json.loads((ROOT / 'images-2_node_hints.json').read_text())['nodes']
        truth = json.loads((ROOT / 'verified_labels.json').read_text())['samples'][2]
        _, nodes, graph, _ = extract_graph(image, uml=True, node_hints=hints)
        self.assertEqual(len(nodes), len(truth['nodes']))
        self.assertEqual({tuple(sorted(edge)) for edge in graph.edges()},
                         {tuple(sorted(edge)) for edge in truth['edges']})

    def test_open_stroke_mode_recovers_labeled_sketch(self):
        image = read_image(ROOT / 'images-2.png')
        _, nodes, graph, _ = extract_graph(image, uml=True, open_strokes=True)
        truth = json.loads((ROOT / 'verified_labels.json').read_text())['samples'][2]
        self.assertTrue(score(nodes, graph.edges(), truth, min(truth['size'])*.02)['exact'])

    def test_open_stroke_mode_recovers_separate_dashed_chart(self):
        folder = Path(__file__).parent / 'datasets' / 'dashed_validation'
        image = read_image(folder / 'flowchart.png')
        truth = json.loads((folder / 'labels.json').read_text())['samples'][0]
        _, nodes, graph, _ = extract_graph(image, uml=True, open_strokes=True)
        self.assertTrue(score(nodes, graph.edges(), truth, min(truth['size'])*.02)['exact'])

    def test_phone_capture_rectification_and_graph(self):
        folder = Path(__file__).parent / 'datasets' / 'dashed_phone_validation'
        labels = json.loads((folder/'prepared'/'labels.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            for sample in labels['samples']:
                result = run(folder/'raw'/sample['image'], Path(temp)/sample['image'],
                             quiet=True, photo=True, uml=True, open_strokes=True)
                self.assertTrue(result['photo_preprocessing']['page_rectified'])
                self.assertEqual(result['photo_preprocessing']['ruled_paper'],
                                 sample['image'] == 'ruled.png')
                edges = [(edge['from'], edge['to']) for edge in result['edges']]
                self.assertTrue(score(result['nodes'], edges, sample,
                                      min(sample['size'])*.02)['exact'])

    def test_evaluate_phone_images_from_raw_coordinates(self):
        folder = Path(__file__).parent/'datasets'/'dashed_phone_validation'/'raw'
        with tempfile.TemporaryDirectory() as temp:
            report = evaluate(folder/'labels.json', Path(temp),
                              photo=True, uml=True, open_strokes=True)
            self.assertEqual(report['summary']['exact_graphs'], 3)

    def test_cropped_real_paper_keeps_original_lighting(self):
        truth = json.loads((ROOT/'verified_labels.json').read_text())['samples']
        settings = [(truth[0], False, False), (truth[1], True, False),
                    (truth[3], True, True)]
        for sample, adaptive, close_gaps in settings:
            image = read_image(ROOT/sample['image'])
            prepared, info = prepare_photo(image)
            self.assertFalse(info['page_rectified'])
            self.assertFalse(info['lighting_corrected'])
            _, nodes, graph, _ = extract_graph(prepared, uml=True, adaptive=adaptive,
                                               close_gaps=close_gaps)
            self.assertTrue(score(nodes, graph.edges(), sample,
                                  min(sample['size'])*.02)['topology_exact'])

    def test_blue_ink_return_wires(self):
        folder = Path(__file__).parent / 'datasets' / 'new_handdrawn_flowchart'
        with tempfile.TemporaryDirectory() as temp:
            result = run(folder / 'flowchart.png', Path(temp), quiet=True,
                         photo=True, uml=True, blue_ink=True, open_strokes=True)
        self.assertEqual(len(result['nodes']), 10)
        edges = {tuple(sorted((edge['from'], edge['to'])))
                 for edge in result['edges']}
        self.assertEqual(len(edges), 13)
        self.assertTrue({(2, 6), (4, 7), (6, 8), (6, 9)} <= edges)
        self.assertEqual(result['summary']['cycle_count'], 4)
        recovered = [edge for edge in result['edges'] if edge.get('detection')]
        self.assertEqual(len(recovered), 4)
        self.assertTrue(all(len(edge['route']) >= 5 for edge in recovered))
        self.assertLess(min(point[0] for edge in recovered
                            for point in edge['route']), 200)

    def test_blue_ink_flow_hypothesis_preserves_visual_evidence(self):
        folder = Path(__file__).parent / 'datasets' / 'new_handdrawn_flowchart'
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            result = run(folder / 'flowchart.png', output, quiet=True,
                         photo=True, uml=True, blue_ink=True, open_strokes=True,
                         infer_topology=True)
            self.assertTrue((output / 'directed_connections.png').exists())
            self.assertTrue((output / 'flow_adjacency.csv').exists())
            self.assertTrue((output / 'flow_edges.csv').exists())
        hypothesis = result['summary']['flow_hypothesis']
        self.assertTrue(hypothesis['complete'])
        self.assertEqual(hypothesis['status'], 'passes_simple_rules')
        self.assertEqual(hypothesis['start_nodes'], [0])
        self.assertEqual(hypothesis['end_nodes'], [3])
        self.assertEqual(hypothesis['visual_edge_count'], 4)
        self.assertEqual(hypothesis['inferred_edge_count'], 9)
        self.assertEqual({(edge['flow_from'], edge['flow_to']) for edge in result['edges']},
                         {(0,1),(1,2),(2,4),(2,6),(4,3),(4,5),(5,6),
                          (6,7),(7,4),(7,8),(8,6),(8,9),(9,6)})
        self.assertEqual(sum(edge['direction'] == 'unknown' for edge in result['edges']), 9)
