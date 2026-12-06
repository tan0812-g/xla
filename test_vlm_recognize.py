import unittest
import json
import io
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np
import networkx as nx

from evaluate import score, score_flow_edges
from image_io import read_image
from vlm_recognize import correct_bottom_return, derive_symbol_graph, main, parse_dgm, recognize


class VlmParserTests(unittest.TestCase):
    def test_webp_is_converted_for_local_model_cli(self):
        image=Path(__file__).parent/'datasets/web_holdout_anhw1/anhw1.webp'
        if not image.is_file():
            self.skipTest('Thiếu ảnh WebP anhw1')
        def fake_run(command,**kwargs):
            path=Path(command[command.index('--image')+1])
            self.assertEqual(path.suffix,'.png')
            self.assertTrue(path.is_file())
            return SimpleNamespace(returncode=0,stderr='',
                                   stdout='diagram flowchart\nnode n1 action "X" @1,1,20,20')
        with tempfile.TemporaryDirectory() as folder, \
             patch('vlm_recognize.shutil.which',return_value='/fake/llama-mtmd-cli'), \
             patch('vlm_recognize.subprocess.run',side_effect=fake_run):
            result=recognize(image,Path(folder)/'result')
        self.assertEqual(result['node_count'],1)
        self.assertEqual(result['image'],'anhw1.webp')

    def test_cli_reports_both_raw_and_symbol_counts(self):
        result = {'node_count':9,'edge_count':9,
                  'symbol_graph':{'node_count':8,'edge_count':8}}
        stream = io.StringIO()
        with patch('vlm_recognize.recognize',return_value=result),redirect_stdout(stream):
            main(['sample.png','--boxes','--output','results/example'])
        self.assertIn('DGM thô: 9 nút, 9 cung',stream.getvalue())
        self.assertIn('đồ thị ký hiệu: 8 nút, 8 cung',stream.getvalue())

    def test_parses_direction_and_boxes_without_losing_equal_signs(self):
        text = ('diagram flowchart dir=TB\n'
                'node n1 terminal "Start" @10,20,100,90\n'
                'node n2 process "i=0" @10,120,110,190\n'
                'edge n1 n2 "yes"\n')
        result = parse_dgm(text)
        self.assertEqual((result['node_count'],result['edge_count']),(2,1))
        self.assertEqual(result['nodes'][1]['label'],'i=0')
        self.assertEqual(result['nodes'][0]['box_1000'],[10,20,100,90])
        self.assertEqual(result['edges'],[{'from':'n1','to':'n2','label':'yes'}])

    def test_rejects_edges_with_unknown_endpoints(self):
        with self.assertRaisesRegex(ValueError,'không tồn tại'):
            parse_dgm('diagram flowchart\nnode n1 oval\nedge n1 n2')

    def test_invalid_box_is_skipped_and_reported(self):
        result=parse_dgm('diagram flowchart\nnode n1 oval @100,50,20,60\n'
                         'node n2 action @200,100,300,180\nedge n1 n2')
        self.assertNotIn('box_1000',result['nodes'][0])
        self.assertEqual(result['nodes'][1]['box_1000'],[200,100,300,180])
        self.assertEqual(result['edge_count'],1)
        self.assertTrue(any('không hợp lệ' in warning for warning in result['warnings']))

    def test_unboxed_wire_junction_collapses_but_drawn_merge_remains(self):
        root = Path(__file__).parent/'datasets'/'new_phone_holdout'
        result = parse_dgm((root/'tadpole_boxes.dgm').read_text())
        image = read_image(root/'anhchup2.jpg')
        symbols = derive_symbol_graph(result,image)
        self.assertEqual((symbols['node_count'],symbols['edge_count']),(8,8))
        self.assertEqual([item['id'] for item in symbols['collapsed_junctions']],['n7'])
        truth = json.loads((root/'labels.json').read_text())['samples'][0]
        edges = [(edge['from'],edge['to']) for edge in symbols['edges']]
        matched = score(symbols['nodes'],edges,truth,min(truth['size'])*.02)
        self.assertTrue(matched['topology_exact'])
        self.assertEqual(matched['correct_types'],8)
        self.assertEqual([item['id'] for item in symbols['parallelogram_corrections']],['n5'])
        flow = score_flow_edges(symbols['nodes'],symbols['edges'],truth,min(truth['size'])*.02)
        self.assertTrue(flow['direction_exact'])
        painted = image.copy()
        h,w = painted.shape[:2]
        box = next(node['box_1000'] for node in result['nodes'] if node['id']=='n7')
        x1,y1,x2,y2 = round(box[0]*w/1000),round(box[1]*h/1000),round(box[2]*w/1000),round(box[3]*h/1000)
        cx,cy = (x1+x2)//2,(y1+y2)//2
        cv2.fillConvexPoly(painted,np.array([[cx,y1+3],[x2-3,cy],[cx,y2-3],[x1+3,cy]],np.int32),(0,0,0))
        drawn = derive_symbol_graph(result,painted)
        self.assertEqual(drawn['node_count'],9)
        self.assertEqual(drawn['collapsed_junctions'],[])

    def test_visible_lower_return_corrects_model_edge(self):
        root = Path(__file__).parent
        raw = parse_dgm((root/'datasets/phone_holdout_2/model_baseline.dgm').read_text())
        image = read_image(root/'datasets/phone_holdout_2/anhtay4.jpg')
        symbols = derive_symbol_graph(raw,image)
        self.assertEqual(symbols['return_corrections'],[
            {'from':'n8','old_to':'n9','to':'n7','evidence':'bottom_U_wire'}])
        truth = json.loads((root/'datasets/phone_holdout_2/labels.json').read_text())['samples'][0]
        edges = [(edge['from'],edge['to']) for edge in symbols['edges']]
        self.assertTrue(score(symbols['nodes'],edges,truth,min(truth['size'])*.02)['exact'])
        self.assertTrue(score_flow_edges(symbols['nodes'],symbols['edges'],truth,
                                         min(truth['size'])*.02)['direction_exact'])

    def test_horizontal_line_alone_does_not_create_return(self):
        graph=nx.DiGraph()
        graph.add_node('decision',shape='diamond',center=[925,835],bbox=[891,771,69,128])
        graph.add_node('right',shape='rectangle',center=[1082,824],bbox=[1031,755,102,138])
        graph.add_node('upper',shape='rectangle',center=[928,603],bbox=[891,538,75,130])
        graph.add_edges_from([('decision','right'),('decision','upper'),('right','upper')])
        image=np.full((2560,1920),220,np.uint8)
        cv2.line(image,(850,960),(1000,960),40,2)
        cv2.line(image,(1010,960),(1150,960),40,2)
        self.assertEqual(correct_bottom_return(image,graph),[])
        self.assertTrue(graph.has_edge('right','upper'))


if __name__ == '__main__':
    unittest.main()
