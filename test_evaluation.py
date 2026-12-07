import unittest
import tempfile
from pathlib import Path
from evaluate import diagnose_directions, diagnose_flow_edges, score, score_directions, score_flow_edges, shape_confusion_counts, validate_sample, evaluate


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.truth={'nodes':[{'id':0,'shape':'oval','center':[10,10]}, {'id':1,'shape':'rectangle','center':[10,100]}], 'edges':[[0,1]]}

    def test_permuted_ids(self):
        nodes=[dict(n,id=9-i) for i,n in enumerate(self.truth['nodes'])]
        self.assertTrue(score(nodes,[(8,9)],self.truth,5)['exact'])

    def test_missing_edge_and_wrong_type(self):
        nodes=[dict(n,shape='oval') for n in self.truth['nodes']]
        result=score(nodes,[],self.truth,5)
        self.assertEqual(result['correct_types'],1)
        self.assertEqual(result['correct_edges'],0)
        self.assertFalse(result['exact'])

    def test_topology_exact_allows_wrong_symbol_type(self):
        nodes=[dict(node,shape='oval') for node in self.truth['nodes']]
        result=score(nodes,[(0,1)],self.truth,5)
        self.assertTrue(result['topology_exact'])
        self.assertFalse(result['exact'])

    def test_duplicate_node_not_double_counted(self):
        nodes=self.truth['nodes']+[dict(self.truth['nodes'][0],id=2)]
        result=score(nodes,[(0,1),(1,2)],self.truth,5)
        self.assertEqual(result['matched_nodes'],2)
        self.assertEqual(result['correct_edges'],1)
        self.assertFalse(result['exact'])

    def test_shape_confusion_tracks_wrong_missing_and_extra_nodes(self):
        truth = {'nodes': [
            {'id': 0, 'shape': 'rectangle', 'center': [10, 10]},
            {'id': 1, 'shape': 'diamond', 'center': [80, 80]},
        ]}
        nodes = [
            {'id': 9, 'shape': 'oval', 'center': [11, 10]},
            {'id': 8, 'shape': 'unknown', 'center': [150, 150]},
        ]
        counts = shape_confusion_counts(nodes, truth, 5)
        self.assertEqual(counts['rectangle']['oval'], 1)
        self.assertEqual(counts['diamond']['missed'], 1)
        self.assertEqual(counts['extra']['unknown'], 1)
        self.assertEqual(sum(sum(row.values()) for row in counts.values()), 3)

    def test_direction_is_scored_separately(self):
        truth={**self.truth,'directed_edges':[[0,1]]}
        nodes=[dict(node,id=9-i) for i,node in enumerate(truth['nodes'])]
        correct=score_directions(nodes,[{'from':9,'to':8,'direction':'arrowhead'}],truth,5)
        self.assertTrue(correct['direction_exact'])
        self.assertEqual(correct['correct_directions'],1)
        reversed_result=score_directions(nodes,[{'from':8,'to':9,'direction':'arrowhead'}],truth,5)
        self.assertEqual(reversed_result['wrong_directions'],1)
        self.assertFalse(reversed_result['direction_exact'])
        unknown=score_directions(nodes,[{'from':9,'to':8,'direction':'unknown'}],truth,5)
        self.assertEqual(unknown['predicted_directions'],0)
        self.assertEqual(unknown['correct_directions'],0)
        self.assertFalse(unknown['direction_exact'])
        self.assertFalse(score_directions(nodes,[],self.truth,5)['direction_labeled'])

    def test_direction_label_must_match_an_edge(self):
        with self.assertRaisesRegex(ValueError,'Hướng cạnh không thuộc'):
            validate_sample({**self.truth,'image':'test.png','size':[200,200],
                             'directed_edges':[[1,1]]})

    def test_flow_labels_allow_two_opposite_wires_but_not_duplicates(self):
        truth = {**self.truth,'image':'test.png','size':[200,200],
                 'flow_edges':[[0,1],[1,0]]}
        validate_sample(truth)
        predicted = [{'from':0,'to':1},{'from':1,'to':0}]
        result = score_flow_edges(truth['nodes'],predicted,truth,5)
        self.assertEqual((result['correct_directions'],result['expected_directions']), (2,2))
        self.assertTrue(result['direction_exact'])
        self.assertFalse(score_flow_edges(truth['nodes'],predicted[:1],truth,5)['direction_exact'])
        with self.assertRaisesRegex(ValueError,'bị lặp'):
            validate_sample({**truth,'flow_edges':[[0,1],[0,1]]})
        with self.assertRaisesRegex(ValueError,'không thuộc'):
            validate_sample({**truth,'flow_edges':[[0,0]]})

    def test_flow_diagnostics_show_missing_extra_and_reversed_arcs(self):
        truth = {'nodes':[{'id':0,'shape':'oval','center':[10,10]},
                          {'id':1,'shape':'rectangle','center':[10,50]},
                          {'id':2,'shape':'diamond','center':[50,50]}],
                 'edges':[[0,1],[1,2]], 'flow_edges':[[0,1],[1,0],[1,2]]}
        nodes = [dict(node,id=node['id']+10) for node in truth['nodes']]
        predicted = [{'from':10,'to':11}, {'from':11,'to':10},
                     {'from':12,'to':11}, {'from':10,'to':11}]
        diagnostics = diagnose_flow_edges(nodes,predicted,truth,5)
        self.assertEqual([row['status'] for row in diagnostics],
                         ['correct','correct','reversed','extra_reversed','extra_duplicate'])
        self.assertEqual(score_flow_edges(nodes,predicted,truth,5)['correct_directions'],2)

    def test_real_development_photo_scores_return_wire_separately(self):
        labels = Path(__file__).parent/'datasets'/'new_pair_validation'/'labels.json'
        with tempfile.TemporaryDirectory() as temp:
            report = evaluate(labels,Path(temp),photo=True,uml=True,
                              open_strokes=True,blue_ink=True,
                              blue_ink_saturation=20,infer_topology=True)
        summary = report['summary']
        self.assertEqual(summary['edge_precision'], 1.0)
        self.assertEqual(summary['edge_recall'], 1.0)
        self.assertEqual((summary['flow_hypothesis_correct_edges'],
                          summary['flow_hypothesis_expected_edges']), (5,5))
        self.assertEqual(summary['flow_hypothesis_recall'], 1.0)
        self.assertEqual((summary['direction_correct_edges'],
                          summary['direction_expected_edges']), (1,1))

    def test_direction_diagnostics_distinguish_failure_causes(self):
        truth = {'nodes': [
            {'id': 0, 'shape': 'oval', 'center': [0, 0]},
            {'id': 1, 'shape': 'oval', 'center': [0, 20]},
            {'id': 2, 'shape': 'oval', 'center': [0, 40]},
            {'id': 3, 'shape': 'oval', 'center': [0, 60]},
        ], 'directed_edges': [[0,1], [1,2], [2,3]]}
        nodes = [dict(node, id=node['id']+10) for node in truth['nodes'][:3]]
        cases = [
            ([{'from': 11, 'to': 10, 'direction': 'arrowhead'}], ['reversed','missing_graph_edge','unmatched_node']),
            ([{'from': 10, 'to': 11, 'direction': 'unknown'},
              {'from': 11, 'to': 12, 'direction': 'arrowhead'}], ['unknown','correct','unmatched_node']),
        ]
        for edges, statuses in cases:
            with self.subTest(statuses=statuses):
                actual = diagnose_directions(nodes, edges, truth, 2)
                self.assertEqual([item['status'] for item in actual], statuses)

    def test_combined_flow_scoring_on_labeled_factorial(self):
        labels = Path(__file__).parent / 'datasets' / 'web_factorial_holdout' / 'labels.json'
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            report = evaluate(labels, output, uml=True, infer_topology=True)
            self.assertTrue((output / 'flow_direction_diagnostics.csv').exists())
            self.assertIn('Hướng đi kết hợp', (output / 'index.html').read_text())
        summary = report['summary']
        self.assertEqual(summary['direction_correct_edges'], 1)
        self.assertEqual(summary['flow_hypothesis_correct_edges'], 8)
        self.assertEqual(summary['flow_hypothesis_wrong_edges'], 0)
        self.assertEqual(summary['flow_hypothesis_exact_images'], 1)

if __name__ == '__main__':
    unittest.main()
