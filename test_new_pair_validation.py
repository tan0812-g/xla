"""Regression checks for two user-supplied diagrams used during development."""
import csv
import tempfile
import unittest
from pathlib import Path

import networkx as nx

from main import run


ROOT = Path(__file__).parent / 'datasets' / 'new_pair_validation'


class NewPairValidationTests(unittest.TestCase):
    def test_grid_photo_keeps_second_physical_return_wire(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            result = run(ROOT / 'handwritten_grid.png', output, quiet=True,
                         photo=True, uml=True, open_strokes=True, blue_ink=True,
                         blue_ink_saturation=20, infer_topology=True)
            graph = nx.read_graphml(output / 'flow_hypothesis.graphml')
            with (output / 'flow_edges.csv').open(encoding='utf-8-sig', newline='') as stream:
                rows = list(csv.DictReader(stream))
            self.assertTrue((output / 'directed_connections.png').exists())
        self.assertEqual([node['shape'] for node in result['nodes']],
                         ['oval', 'rectangle', 'oval', 'diamond', 'rectangle'])
        self.assertEqual({frozenset((edge['from'], edge['to'])) for edge in result['edges']},
                         {frozenset(pair) for pair in [(0,1),(1,3),(3,2),(3,4)]})
        self.assertEqual([(wire['from'],wire['to']) for wire in result['return_wires']], [(4,3)])
        self.assertEqual(result['summary']['return_wire_count'], 1)
        self.assertEqual(result['summary']['flow_hypothesis']['edge_count'], 5)
        self.assertEqual(result['summary']['flow_hypothesis']['cycle_count'], 1)
        self.assertEqual(result['summary']['flow_hypothesis']['status'], 'passes_simple_rules')
        self.assertTrue(graph.has_edge('3','4') and graph.has_edge('4','3'))
        self.assertIn({'from':'4','to':'3','basis':'graph_topology',
                       'visual_direction':'unknown'}, rows)

    def test_digital_flowchart_excludes_unboxed_output_text(self):
        with tempfile.TemporaryDirectory() as temp:
            result = run(ROOT / 'digital_flowchart.png', Path(temp), quiet=True,
                         photo=True, uml=True, open_strokes=True, infer_topology=True)
        self.assertEqual([node['shape'] for node in result['nodes']],
                         ['oval','rectangle','rectangle','diamond','rectangle','diamond'])
        self.assertEqual({frozenset((edge['from'],edge['to'])) for edge in result['edges']},
                         {frozenset(pair) for pair in [(0,1),(1,2),(2,3),(3,4),(3,5),(5,2)]})
        self.assertEqual(result['summary']['return_wire_count'], 0)
        self.assertEqual(result['summary']['flow_hypothesis']['status'], 'issues')
        self.assertEqual(result['summary']['flow_hypothesis']['cycle_count'], 1)


if __name__ == '__main__':
    unittest.main()
