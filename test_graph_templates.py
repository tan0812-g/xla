import unittest
import networkx as nx
from graph_templates import recognize_template


class GraphTemplateTests(unittest.TestCase):
    def test_match_ignores_ids_and_positions(self):
        graph=nx.Graph()
        graph.add_node(90,shape='oval',center=[500,200])
        graph.add_node(12,shape='rectangle',center=[100,200])
        graph.add_node(37,shape='oval',center=[300,50])
        graph.add_edges_from([(90,12),(12,37)])
        result=recognize_template(graph)
        self.assertEqual(result['matches'][0]['name'],'linear_process')
        self.assertEqual(result['matches'][0]['node_mapping']['12'],'process')

    def test_wrong_shape_or_connectivity_does_not_match(self):
        graph=nx.Graph()
        graph.add_nodes_from([(0,{'shape':'oval'}),(1,{'shape':'rectangle'}),(2,{'shape':'oval'})])
        graph.add_edges_from([(0,1),(0,2)])
        result=recognize_template(graph)
        self.assertEqual(result['matches'][0]['name'],'path_graph')
        self.assertEqual(result['matches'][0]['match_type'],'topology_only')
        graph.remove_edge(0,2)
        graph.add_edge(1,2)
        graph.nodes[1]['shape']='unknown'
        result=recognize_template(graph)
        self.assertEqual(result['matches'][0]['name'],'path_graph')
        self.assertEqual(result['matches'][0]['match_type'],'topology_only')

    def test_empty_has_no_template(self):
        self.assertEqual(recognize_template(nx.Graph())['status'],'no_match')
