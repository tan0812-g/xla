import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from main import preprocess, run, extract_graph
from recognition import build_graph, detect_nodes
from direction import orient_edges
from graph_analysis import analyze_directions, check_simple_flowchart
import networkx as nx
from benchmark import variants
from evaluate import score_directions
from image_io import read_image
from generate_branch_validation import branch_case
import json


class DirectionTests(unittest.TestCase):
    def test_elbow_connectors_into_diamond(self):
        for arrows in (False,True):
            for horizontal in (False,True):
                with self.subTest(arrows=arrows,horizontal=horizontal):
                    image,truth=branch_case(reverse=True,arrows=arrows)
                    if horizontal:
                        height=image.shape[0]
                        image=cv2.rotate(image,cv2.ROTATE_90_CLOCKWISE)
                        for node in truth['nodes']:
                            x,y=node['center']
                            node['center']=[height-1-y,x]
                    binary=preprocess(image)
                    nodes=detect_nodes(binary)
                    graph=build_graph(nodes,binary)
                    self.assertEqual(len(graph.edges()),3)
                    measured=score_directions(nodes,orient_edges(nodes,graph,binary),truth,18)
                    self.assertTrue(measured['direction_exact'])

    def test_vertical_arrowheads(self):
        result = self._run('sodo.png')
        self.assertEqual([(e['from'],e['to'],e['direction']) for e in result['edges']],
                         [(0,1,'arrowhead'),(1,2,'arrowhead')])
        self.assertEqual(result['summary']['arrowhead_edges'],2)
        self.assertTrue(result['summary']['direction_complete'])
        self.assertEqual(result['summary']['flow_start_nodes'],[0])
        self.assertEqual(result['summary']['flow_end_nodes'],[2])
        self.assertEqual(result['known_direction_adjacency'],{'0':[1],'1':[2],'2':[]})
        self.assertEqual(result['summary']['flow_structure']['status'],'passes_simple_rules')

    def test_decision_arrowheads(self):
        result = self._run('sample_decision.png')
        known = {(e['from'],e['to']) for e in result['edges'] if e['direction']=='arrowhead'}
        self.assertTrue(known.issubset({(0,1),(1,2),(1,3)}))
        self.assertIn((1,2),known)
        self.assertIn((1,3),known)

    def test_branch_arrowheads(self):
        result = self._run('sample_branch.png')
        self.assertEqual({(e['from'],e['to']) for e in result['edges'] if e['direction']=='arrowhead'},
                         {(0,1),(0,2),(1,3),(2,4)})
        self.assertEqual(result['summary']['flow_structure']['status'],'passes_simple_rules')

    def test_arrow_points_up(self):
        image=np.full((600,900,3),255,np.uint8)
        for y in (100,430):
            cv2.ellipse(image,(450,y),(110,45),0,0,360,(0,0,0),4)
        cv2.arrowedLine(image,(450,385),(450,170),(0,0,0),4,tipLength=.12)
        binary=preprocess(image)
        nodes=detect_nodes(binary)
        graph=build_graph(nodes,binary)
        self.assertEqual(orient_edges(nodes,graph,binary),
                         [{'from':1,'to':0,'direction':'arrowhead'}])

    def test_arrowless_edge_stays_unknown(self):
        image=np.full((600,900,3),255,np.uint8)
        for y in (100,430):
            cv2.ellipse(image,(450,y),(110,45),0,0,360,(0,0,0),4)
        cv2.line(image,(450,145),(450,385),(0,0,0),4)
        binary=preprocess(image)
        nodes=detect_nodes(binary)
        graph=build_graph(nodes,binary)
        self.assertEqual(orient_edges(nodes,graph,binary)[0]['direction'],'unknown')

    def test_shared_port_does_not_duplicate_arrowhead(self):
        folder = Path(__file__).parent / 'datasets' / 'web_factorial_holdout'
        truth = json.loads((folder / 'labels.json').read_text())['samples'][0]
        _, nodes, graph, edges = extract_graph(read_image(folder / truth['image']),
                                               uml=True, infer_topology=True)
        self.assertEqual(graph.number_of_edges(), 8)
        measured = score_directions(nodes, edges, truth, min(truth['size'])*.02)
        self.assertEqual(measured['predicted_directions'], 1)
        self.assertEqual(measured['wrong_directions'], 0)
        self.assertEqual(measured['correct_directions'], 1)
        inferred = [{'from': edge['inferred_from'], 'to': edge['inferred_to'],
                     'direction': 'arrowhead'}
                    for edge in edges if 'inferred_from' in edge]
        inferred_score = score_directions(nodes, inferred, truth,
                                          min(truth['size'])*.02)
        self.assertEqual(inferred_score['correct_directions'], 8)
        self.assertEqual(inferred_score['wrong_directions'], 0)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            result = run(folder / truth['image'], output, quiet=True,
                         uml=True, infer_topology=True)
            self.assertTrue((output / 'directed_connections.png').exists())
            self.assertTrue((output / 'flow_edges.csv').exists())
            self.assertTrue((output / 'flow_hypothesis.graphml').exists())
        flow = result['summary']['flow_hypothesis']
        self.assertTrue(flow['complete'])
        self.assertEqual(flow['start_nodes'], [0])
        self.assertEqual(flow['end_nodes'], [7])
        self.assertEqual(flow['conflict_edge_count'], 0)

    def test_horizontal_arrowheads_after_rotation(self):
        cases=[('sodo.png',{(2,1),(1,0)}),
               ('sample_branch.png',{(2,1),(2,4),(1,0),(4,3)}),
               ('sample_decision.png',{(2,1),(1,0),(1,3)})]
        for name,expected in cases:
            with self.subTest(image=name):
                image=cv2.rotate(cv2.imread(str(Path(__file__).parent/name)),cv2.ROTATE_90_CLOCKWISE)
                binary=preprocess(image)
                nodes=detect_nodes(binary)
                graph=build_graph(nodes,binary)
                oriented=orient_edges(nodes,graph,binary)
                self.assertEqual({(e['from'],e['to']) for e in oriented if e['direction']=='arrowhead'},expected)
                self.assertTrue(all(e['direction']=='arrowhead' for e in oriented))

    def test_arrowless_horizontal_edge_stays_unknown(self):
        image=np.full((600,900,3),255,np.uint8)
        for x in (230,650):
            cv2.ellipse(image,(x,300),(110,45),0,0,360,(0,0,0),4)
        cv2.line(image,(340,300),(540,300),(0,0,0),4)
        binary=preprocess(image)
        nodes=detect_nodes(binary)
        graph=build_graph(nodes,binary)
        self.assertEqual(len(graph.edges()),1)
        self.assertEqual(orient_edges(nodes,graph,binary)[0]['direction'],'unknown')

    def test_rotated_branch_does_not_reverse_arrow(self):
        root=Path(__file__).parent
        truth=next(item for item in json.loads((root/'sample_labels.json').read_text())['samples']
                   if item['image']=='sample_branch.png')
        source=cv2.imread(str(root/'sample_branch.png'))
        rotated,label=next((image,labels) for name,image,labels in variants(source,truth)
                           if name=='rotate_10deg')
        binary=preprocess(rotated)
        nodes=detect_nodes(binary)
        oriented=orient_edges(nodes,build_graph(nodes,binary),binary)
        measured=score_directions(nodes,oriented,label,min(binary.shape)*0.02)
        self.assertEqual(measured['wrong_directions'],0)

    def test_partial_directions_do_not_claim_flow_endpoints(self):
        graph, summary = analyze_directions(range(3),[
            {'from':0,'to':1,'direction':'arrowhead'},
            {'from':1,'to':2,'direction':'unknown'}])
        self.assertEqual(list(graph.edges()),[(0,1)])
        self.assertFalse(summary['direction_complete'])
        self.assertIsNone(summary['flow_start_nodes'])
        self.assertIsNone(summary['flow_end_nodes'])
        self.assertIsNone(summary['directed_cycle_count'])
        undirected=nx.Graph()
        undirected.add_nodes_from([(0,{'shape':'oval'}),(1,{'shape':'rectangle'}),(2,{'shape':'oval'})])
        undirected.add_edges_from([(0,1),(1,2)])
        self.assertEqual(check_simple_flowchart(undirected,graph,False)['status'],'not_checked')

    def test_skewed_arrowless_edges_stay_unknown(self):
        image=np.full((600,900,3),255,np.uint8)
        cv2.rectangle(image,(330,60),(570,160),(0,0,0),4)
        cv2.rectangle(image,(330,420),(570,520),(0,0,0),4)
        cv2.line(image,(450,160),(450,420),(0,0,0),4)
        for angle in (-10, -3, 3, 10):
            with self.subTest(angle=angle):
                matrix=cv2.getRotationMatrix2D((450,300),angle,1)
                binary=preprocess(cv2.warpAffine(image,matrix,(900,600),borderValue=(255,255,255)))
                nodes=detect_nodes(binary)
                graph=build_graph(nodes,binary)
                self.assertEqual(len(graph.edges()),1)
                self.assertEqual(orient_edges(nodes,graph,binary)[0]['direction'],'unknown')

    def test_scaled_and_skewed_development_directions(self):
        root=Path(__file__).parent
        totals={'half_size':0,'rotate_3deg':0,'rotate_10deg':0}
        for truth in json.loads((root/'sample_labels.json').read_text())['samples']:
            for name,image,label in variants(read_image(root/truth['image']),truth):
                if name not in totals:
                    continue
                binary=preprocess(image)
                nodes=detect_nodes(binary)
                measured=score_directions(nodes,orient_edges(nodes,build_graph(nodes,binary),binary),
                                          label,min(binary.shape)*.02)
                self.assertEqual(measured['wrong_directions'],0)
                totals[name]+=measured['correct_directions']
        self.assertEqual(totals,dict.fromkeys(totals,9))

    def test_simple_rules_catch_bad_decision(self):
        undirected=nx.Graph()
        undirected.add_node(0,shape='oval')
        undirected.add_node(1,shape='diamond')
        undirected.add_node(2,shape='oval')
        undirected.add_edges_from([(0,1),(1,2)])
        directed=nx.DiGraph([(0,1),(1,2)])
        checked=check_simple_flowchart(undirected,directed,True)
        self.assertEqual(checked['status'],'issues')
        self.assertTrue(any('hai nhánh' in issue for issue in checked['issues']))

    def test_simple_rules_allow_three_way_decision(self):
        graph=nx.DiGraph([(0,1),(1,2),(1,3),(1,4),(2,5),(3,5),(4,5)])
        undirected=graph.to_undirected()
        nx.set_node_attributes(undirected,{0:'oval',1:'diamond',2:'oval',
                                           3:'rectangle',4:'oval',5:'oval'},'shape')
        self.assertEqual(check_simple_flowchart(undirected,graph,True)['status'],
                         'passes_simple_rules')

    def test_detected_directed_cycle(self):
        _, summary = analyze_directions(range(3),[
            {'from':0,'to':1,'direction':'arrowhead'},
            {'from':1,'to':2,'direction':'arrowhead'},
            {'from':2,'to':0,'direction':'arrowhead'}])
        self.assertTrue(summary['direction_complete'])
        self.assertEqual(summary['directed_cycle_count'],1)
        self.assertEqual(summary['flow_start_nodes'],[])

    def _run(self,name):
        with tempfile.TemporaryDirectory() as folder:
            return run(Path(__file__).parent/name,Path(folder),quiet=True)


if __name__=='__main__':
    unittest.main()
