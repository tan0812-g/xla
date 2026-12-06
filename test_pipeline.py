"""Chạy: python3 -m unittest -v test_pipeline.py."""
import unittest
from pathlib import Path
import cv2
import networkx as nx
from main import preprocess
from recognition import detect_nodes, build_graph
from graph_analysis import analyze_graph, draw_graph
from generate_decision_sample import decision_image


class PipelineTests(unittest.TestCase):
    def test_decision_branch(self):
        for scale in [0.5,1.0,1.5]:
            with self.subTest(scale=scale):
                b=preprocess(cv2.resize(decision_image(),None,fx=scale,fy=scale))
                nodes=detect_nodes(b)
                graph=build_graph(nodes,b)
                self.assertEqual([n['shape'] for n in nodes],['oval','diamond','oval','oval'])
                self.assertEqual(set(graph.edges()),{(0,1),(1,2),(1,3)})
                self.assertEqual(analyze_graph(graph)['branch_nodes'],[1])
                self.assertEqual(analyze_graph(graph)['diagram_type'],'decision_layout')
                self.assertEqual(analyze_graph(graph)['shape_counts'],{'diamond':1,'oval':3})

    def test_existing_samples(self):
        cases = [
            ('sodo.png', ['oval','rectangle','oval'], {(0,1),(1,2)}, 'linear', [(900,180),(900,550),(900,900)]),
            ('sample_branch.png', ['oval','rectangle','rectangle','oval','oval'],
             {(0,1),(0,2),(1,3),(2,4)}, 'branching_layout', [(900,150),(540,600),(1260,600),(540,940),(1260,940)]),
            ('sample_disconnected.png', ['oval','oval'], set(), 'disconnected', [(230,270),(650,270)])]
        for name, shapes, edges, category, centers in cases:
            image = cv2.imread(str(Path(__file__).parent/name))
            self.assertIsNotNone(image)
            for scale in [0.5,1.0]:
                with self.subTest(name=name,scale=scale):
                    b=preprocess(cv2.resize(image,None,fx=scale,fy=scale))
                    nodes=detect_nodes(b); graph=build_graph(nodes,b)
                    self.assertEqual([n['shape'] for n in nodes],shapes)
                    self.assertEqual(set(graph.edges()),edges)
                    self.assertEqual(analyze_graph(graph)['diagram_type'],category)
                    for node, expected in zip(nodes,centers):
                        for actual, coordinate in zip(node['center'],expected):
                            self.assertAlmostEqual(actual,coordinate*scale,delta=5)

    def test_empty_and_isolated(self):
        graph=nx.Graph()
        self.assertEqual(analyze_graph(graph)['diagram_type'],'empty')
        self.assertEqual(draw_graph(graph).shape,(700,1000,3))
        graph.add_node(0,shape='oval',center=[100,100])
        self.assertEqual(analyze_graph(graph)['diagram_type'],'single_symbol')
        graph.add_node(1,shape='rectangle',center=[100,300])
        self.assertEqual(analyze_graph(graph)['diagram_type'],'disconnected')

    def test_inverted_background(self):
        cases=[('sodo.png',['oval','rectangle','oval'],{(0,1),(1,2)}),
               ('sample_branch.png',['oval','rectangle','rectangle','oval','oval'],{(0,1),(0,2),(1,3),(2,4)}),
               ('sample_decision.png',['oval','diamond','oval','oval'],{(0,1),(1,2),(1,3)}),
               ('sample_disconnected.png',['oval','oval'],set())]
        for name,shapes,edges in cases:
            with self.subTest(image=name):
                image=cv2.imread(str(Path(__file__).parent/name))
                inverted=255-image
                binary=preprocess(inverted)
                nodes=detect_nodes(binary)
                graph=build_graph(nodes,binary)
                self.assertEqual([n['shape'] for n in nodes],shapes)
                self.assertEqual(set(graph.edges()),edges)

    def test_disconnected_symbols_and_blank_image(self):
        import numpy as np
        image=np.full((600,900,3),255,np.uint8)
        cv2.ellipse(image,(230,270),(140,65),0,0,360,(0,0,0),4)
        cv2.ellipse(image,(650,270),(140,65),0,0,360,(0,0,0),4)
        binary=preprocess(image)
        nodes=detect_nodes(binary)
        graph=build_graph(nodes,binary)
        self.assertEqual(len(nodes),2)
        self.assertEqual(list(graph.edges()),[])
        self.assertEqual(analyze_graph(graph)['diagram_type'],'disconnected')
        self.assertTrue(analyze_graph(graph)['warnings'])
        blank=np.full((600,900,3),255,np.uint8)
        empty=build_graph(detect_nodes(preprocess(blank)),preprocess(blank))
        self.assertEqual(analyze_graph(empty)['diagram_type'],'empty')
        self.assertTrue(analyze_graph(empty)['warnings'])

    def test_rotated_layouts(self):
        cases=[('sodo.png',3,{(0,1),(1,2)},'linear'),
               ('sample_branch.png',5,{(0,1),(1,2),(2,4),(3,4)},'branching_layout'),
               ('sample_decision.png',4,{(0,1),(1,2),(1,3)},'decision_layout'),
               ('sample_disconnected.png',2,set(),'disconnected')]
        for name,count,edges,category in cases:
            with self.subTest(image=name):
                image=cv2.rotate(cv2.imread(str(Path(__file__).parent/name)),cv2.ROTATE_90_CLOCKWISE)
                binary=preprocess(image)
                nodes=detect_nodes(binary)
                graph=build_graph(nodes,binary)
                self.assertEqual(len(nodes),count)
                self.assertEqual(set(graph.edges()),edges)
                self.assertEqual(analyze_graph(graph)['diagram_type'],category)

if __name__ == '__main__':
    unittest.main()
