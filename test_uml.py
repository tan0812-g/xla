import unittest
import json
from collections import Counter
import cv2
import numpy as np
from main import preprocess, extract_graph
from recognition import detect_uml_nodes, detect_blue_filled_rectangles
from recognition import remove_uml_frames, bridge_uml_crossings, build_graph
from direction import orient_edges
from image_io import read_image
from pathlib import Path
from benchmark import variants
from evaluate import score, score_flow_edges


class UMLTests(unittest.TestCase):
    def test_filled_blue_boxes_ignore_thin_annotation_lines(self):
        image=read_image(Path(__file__).parent/'datasets/independent_web_check/flowchart1.jpg')
        nodes=detect_blue_filled_rectangles(image)
        self.assertEqual(len(nodes),4)
        self.assertEqual([node['shape'] for node in nodes],['rectangle']*4)
        self.assertEqual([node['center'][1] for node in nodes],[130,277,415,572])

    def test_filled_blue_boxes_preserve_parallel_return(self):
        image=read_image(Path(__file__).parent/'datasets/independent_web_check/flowchart1.jpg')
        _, nodes, graph, edges=extract_graph(image,uml=True,adaptive=True,
                                             close_gaps=True,infer_topology=True)
        self.assertEqual(len(nodes),4)
        self.assertEqual({frozenset(edge) for edge in graph.edges()},
                         {frozenset(pair) for pair in ((0,1),(1,2),(2,3))})
        self.assertEqual([(wire['from'],wire['to'])
                          for wire in graph.graph.get('return_wires',[])],[(2,1)])
        self.assertEqual({(edge['flow_from'],edge['flow_to']) for edge in edges},
                         {(0,1),(1,2),(2,3)})

    def test_handdrawn_slanted_output_is_parallelogram(self):
        image=read_image(Path(__file__).parent/'datasets/user_flowcharts/images-4.jpeg')
        _,nodes,graph,_=extract_graph(image,uml=True,adaptive=True)
        self.assertEqual([node['shape'] for node in nodes],
                         ['oval','rectangle','rectangle','diamond','parallelogram','oval'])
        self.assertEqual(graph.number_of_edges(),5)

    def test_old_images_survive_seven_image_variants(self):
        root=Path(__file__).parent
        cases=[('datasets/independent_web_check/labels.json','flowchart1.jpg',
                dict(uml=True,adaptive=True,close_gaps=True,infer_topology=True)),
               ('datasets/user_flowcharts/verified_labels.json','images-4.jpeg',
                dict(uml=True,adaptive=True))]
        for labels_name,image_name,options in cases:
            labels_path=root/labels_name
            data=json.loads(labels_path.read_text())
            truth=next(sample for sample in data['samples'] if sample['image']==image_name)
            image=read_image(labels_path.parent/image_name)
            for name,transformed,target in variants(image,truth):
                with self.subTest(image=image_name,variant=name):
                    _,nodes,graph,edges=extract_graph(transformed,**options)
                    tolerance=min(transformed.shape[:2])*.02
                    self.assertTrue(score(nodes,graph.edges(),target,tolerance)['exact'])
                    if 'flow_edges' in target:
                        arcs=[{'from':edge['flow_from'],'to':edge['flow_to']}
                              for edge in edges if 'flow_from' in edge]
                        arcs.extend(graph.graph.get('return_wires',[]))
                        self.assertTrue(score_flow_edges(nodes,arcs,target,tolerance)['direction_exact'])

    def test_handdrawn_curved_output_in_loop(self):
        image=read_image(Path(__file__).parent/'datasets/handdrawn_validation/loop_flowchart.jpeg')
        _,nodes,graph,edges=extract_graph(image,uml=True,adaptive=True,
                                           close_gaps=True,infer_topology=True)
        self.assertEqual(len(nodes),11)
        curved=min(nodes,key=lambda node:np.hypot(node['center'][0]-76,
                                                   node['center'][1]-204))
        self.assertEqual(curved['shape'],'oval')
        self.assertEqual(graph.number_of_edges(),11)
        self.assertEqual(len(edges),11)

    def test_web_predefined_processes_and_bottom_return_bus(self):
        root=Path(__file__).parent
        labels=root/'datasets/web_holdout_anhw2/labels.json'
        truth=json.loads(labels.read_text())['samples'][0]
        image=read_image(labels.parent/truth['image'])
        _,nodes,graph,edges=extract_graph(image,uml=True,adaptive=True,
                                           infer_topology=True)
        pairs=list(graph.edges())+[(wire['from'],wire['to'])
                                   for wire in graph.graph.get('return_wires',[])]
        tolerance=min(image.shape[:2])*.02
        self.assertTrue(score(nodes,pairs,truth,tolerance)['exact'])
        arcs=[{'from':edge['flow_from'],'to':edge['flow_to']}
              for edge in edges if 'flow_from' in edge]
        arcs.extend(graph.graph.get('return_wires',[]))
        self.assertTrue(score_flow_edges(nodes,arcs,truth,tolerance)['direction_exact'])

    def test_small_symbols_and_footer_filter(self):
        image=np.full((1000,800,3),255,np.uint8)
        cv2.circle(image,(200,100),10,(0,0,0),-1)
        cv2.rectangle(image,(100,180),(300,260),(0,0,0),2)
        cv2.polylines(image,[np.array([[400,365],[470,400],[400,435],[330,400]])],True,(0,0,0),2)
        cv2.circle(image,(400,600),12,(0,0,0),2)
        cv2.circle(image,(400,600),6,(0,0,0),-1)
        cv2.rectangle(image,(40,850),(760,980),(0,0,0),2)
        nodes=detect_uml_nodes(preprocess(image))
        self.assertEqual(Counter(n['shape'] for n in nodes),
                         Counter(start=1,end=1,rectangle=1,diamond=1))
        self.assertTrue(all(n['center'][1]<850 for n in nodes))

    def test_empty_page(self):
        self.assertEqual(detect_uml_nodes(np.zeros((1000,800),np.uint8)),[])

    def test_pdf_registration_page_connections(self):
        image=Path(__file__).parent/'datasets/activity_pdf/page_06.png'
        binary=preprocess(read_image(image))
        nodes=detect_uml_nodes(binary)
        graph=build_graph(nodes,remove_uml_frames(binary),.003)
        self.assertEqual([n['shape'] for n in nodes],
                         ['start','rectangle','rectangle','rectangle','diamond',
                          'rectangle','end','rectangle','rectangle','end'])
        self.assertEqual({tuple(sorted(edge)) for edge in graph.edges()},
                         {(0,1),(1,2),(2,3),(3,4),(4,5),(4,7),(5,6),(7,8),(8,9)})
        directions=orient_edges(nodes,graph,remove_uml_frames(binary),_scale=500)
        known={(edge['from'],edge['to']) for edge in directions if edge['direction']=='arrowhead'}
        self.assertEqual(known,{(0,1),(1,2),(2,3),(3,4),(4,5),(4,7),(5,6),(7,8),(8,9)})
        self.assertEqual(sum(edge['direction']=='unknown' for edge in directions),0)

    def test_pdf_search_page_crosses_swimlane(self):
        image=Path(__file__).parent/'datasets/activity_pdf/page_07.png'
        clean=remove_uml_frames(preprocess(read_image(image)))
        nodes=detect_uml_nodes(clean)
        graph=build_graph(nodes,bridge_uml_crossings(clean),.003)
        self.assertEqual(len(nodes),10)
        self.assertEqual([n['shape'] for n in nodes].count('unknown'),0)
        self.assertEqual({tuple(sorted(edge)) for edge in graph.edges()},
                         {(0,1),(1,2),(2,3),(3,4),(4,5),(4,7),(5,6),(7,8),(8,9)})
