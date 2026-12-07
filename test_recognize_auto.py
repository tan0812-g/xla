import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from recognize_auto import (build_edge_proposal, check_visual_alignment,
                            choose_digital_consensus, choose_review_candidate,
                            inspect_long_model_edges,
                            recognize_auto)
from image_io import read_image
from vlm_recognize import derive_symbol_graph


class AutoRecognitionTests(unittest.TestCase):
    def test_screen_capture_keeps_second_decision_diamond(self):
        image = Path(__file__).parent / 'datasets/digital_small/anhw4_screen_capture.png'
        with tempfile.TemporaryDirectory() as temp:
            folder, decision = recognize_auto(image, Path(temp) / 'result',
                                              use_model=False)
            result = json.loads((folder / decision['result']).read_text())
        decisions = [node for node in result['nodes']
                     if node['shape'] == 'diamond']
        self.assertEqual(len(result['nodes']), 10)
        self.assertEqual(len(decisions), 2)
        self.assertTrue(any(abs(node['center'][0] - 568) < 10 and
                            abs(node['center'][1] - 377) < 10
                            for node in decisions))

    def test_native_chain_restores_symbol_missed_by_standard_mode(self):
        dataset = Path(__file__).parent / 'datasets/user_flowcharts'
        with tempfile.TemporaryDirectory() as temp:
            _, decision = recognize_auto(
                dataset / 'images-4.jpeg', Path(temp) / 'result', use_model=False,
                labels=dataset / 'verified_labels.json')
        self.assertEqual(decision['mode'], 'native_adaptive')
        self.assertEqual(decision['evaluation_summary']['exact_graphs'], 1)

    def test_native_open_strokes_preserves_edges_lost_by_page_rectification(self):
        dataset = Path(__file__).parent / 'datasets/user_flowcharts'
        with tempfile.TemporaryDirectory() as temp:
            _, decision = recognize_auto(
                dataset / 'images-2.png', Path(temp) / 'result', use_model=False,
                labels=dataset / 'verified_labels.json')
        self.assertEqual(decision['mode'], 'native_open_strokes')
        self.assertEqual(decision['evaluation_summary']['exact_graphs'], 1)
        self.assertEqual(decision['status'], 'needs_manual_review')

    def test_small_digital_loop_keeps_arrow_into_decision(self):
        dataset = Path(__file__).parent / 'datasets/web_holdout_anhw1'
        with tempfile.TemporaryDirectory() as temp:
            _, decision = recognize_auto(
                dataset / 'anhw1.webp', Path(temp) / 'result', use_model=False,
                labels=dataset / 'labels.json')
        self.assertEqual(decision['mode'], 'digital_upscaled')
        self.assertTrue(decision['evaluation_summary']['flow']['direction_exact'])

    def test_filled_diagram_projects_shared_exit_and_feedback(self):
        dataset = Path(__file__).parent / 'datasets/digital_filled_junction'
        with tempfile.TemporaryDirectory() as temp:
            folder, decision = recognize_auto(
                dataset / 'anhw6.png', Path(temp) / 'result', use_model=False,
                labels=dataset / 'labels.json')
            result = json.loads((folder / decision['result']).read_text())
        self.assertEqual(decision['mode'], 'digital_filled')
        self.assertTrue(decision['evaluation_summary']['exact'])
        self.assertTrue(decision['evaluation_summary']['flow']['direction_exact'])
        feedback = [edge for edge in result['edges']
                    if edge['flow_from'] in (3, 4) and edge['flow_to'] == 1]
        self.assertEqual(len(feedback), 2)
        for edge in feedback:
            self.assertEqual(edge['flow_basis'], 'graph_topology')
            self.assertGreaterEqual(max(x for x, y in edge['route']), 500)

    def test_digital_arrows_cross_label_gaps_and_preserve_both_directions(self):
        dataset = Path(__file__).parent / 'datasets/digital_labeled_arrows'
        with tempfile.TemporaryDirectory() as temp:
            folder, decision = recognize_auto(
                dataset / 'anhw5.webp', Path(temp) / 'result', use_model=False,
                labels=dataset / 'labels.json')
            result = json.loads((folder / decision['result']).read_text())
        self.assertEqual(decision['mode'], 'digital_straight')
        self.assertEqual(decision['status'], 'flow_detected')
        self.assertEqual({node['id'] for node in result['nodes']
                          if node.get('outline') == 'rounded_rectangle'}, {1, 7, 10, 11})
        self.assertEqual(result['summary']['flow_hypothesis']['issues'], [])
        self.assertTrue(decision['evaluation_summary']['exact'])
        self.assertTrue(decision['evaluation_summary']['flow']['direction_exact'])
        self.assertEqual(result['summary']['flow_hypothesis']['visual_edge_count'], 13)
        self.assertEqual(len(result['return_wires']), 1)

    def test_small_digital_diagram_follows_shared_wire_to_end(self):
        dataset = Path(__file__).parent / 'datasets/digital_small'
        with tempfile.TemporaryDirectory() as temp:
            folder, decision = recognize_auto(
                dataset / 'anhw4.png', Path(temp) / 'result', use_model=False,
                labels=dataset / 'labels.json')
            result = json.loads((folder / decision['result']).read_text())
        evaluation = decision['evaluation_summary']
        self.assertTrue(evaluation['exact'])
        self.assertTrue(evaluation['flow']['direction_exact'])
        branch = next(edge for edge in result['edges']
                      if (edge.get('flow_from'), edge.get('flow_to')) == (5, 8))
        route = branch['route']
        if branch['from'] != 5:
            route = route[::-1]
        self.assertTrue(any(abs(x - 93) <= 2 and abs(y - 301) <= 2 for x, y in route))
        self.assertTrue(any(abs(x - 93) <= 2 and abs(y - 431) <= 2 for x, y in route))
        self.assertEqual(decision['status'], 'needs_manual_review')

    def test_clean_web_diagram_selects_digital_geometry(self):
        image=Path(__file__).parent/'datasets/web_holdout_anhw2/anhw2.webp'
        with tempfile.TemporaryDirectory() as temp:
            _,decision=recognize_auto(image,Path(temp)/'result',use_model=False)
            self.assertEqual((decision['backend'],decision['mode']),
                             ('geometric','digital_adaptive'))
            self.assertEqual(decision['node_count'],15)

    def test_digital_consensus_accepts_agreeing_cyclic_diagram(self):
        root=Path(__file__).parent
        image=root/'datasets/web_holdout_anhw1/anhw1.webp'
        runs=list((root/'results/web_holdout_anhw1_initial/trials').glob('anhw1_*'))
        if not image.is_file() or not runs:
            self.skipTest('Thiếu ảnh hoặc lần chạy đầu anhw1')
        comparison=json.loads((runs[0]/'comparison.json').read_text(encoding='utf-8'))
        choice=choose_digital_consensus(image,runs[0],comparison)
        self.assertEqual(choice['mode'],'standard')

    def test_ruled_phone_gap_and_self_loop_are_not_proposed(self):
        root=Path(__file__).parent
        image=root/'datasets/phone_holdout_6/anht10.jpg'
        raw=root/'results/phone_holdout_6_anht10_initial/model/result.json'
        if not image.is_file() or not raw.is_file():
            self.skipTest('Thiếu ảnh hoặc đầu ra mô hình anht10')
        graph=derive_symbol_graph(json.loads(raw.read_text(encoding='utf-8')),
                                  read_image(image))
        by_id={node['id']:node for node in graph['nodes']}
        self.assertEqual((by_id['n7']['shape'],by_id['n11']['shape']),('oval','oval'))
        proposal=build_edge_proposal(graph,inspect_long_model_edges(image,graph))
        pairs={(edge['from'],edge['to']) for edge in proposal['edges']}
        self.assertEqual(proposal['edge_count'],11)
        self.assertNotIn(('n2','n3'),pairs)
        self.assertNotIn(('n11','n11'),pairs)
        self.assertIn(('n5','n7'),pairs)
        self.assertIn(('n6','n7'),pairs)

    def test_dark_upper_elbow_preserves_visible_decision_branch(self):
        root=Path(__file__).parent
        image=root/'datasets/phone_holdout_7/anht11.jpg'
        model=root/'results/phone_holdout_7_anht11_model_baseline/model/symbol_graph.json'
        labels=root/'datasets/phone_holdout_7/labels.json'
        if not all(path.is_file() for path in (image,model,labels)):
            self.skipTest('Thiếu ảnh và đồ thị anht11')
        from vlm_recognize import evaluate_symbol_graph
        graph=json.loads(model.read_text(encoding='utf-8'))
        evidence=inspect_long_model_edges(image,graph)
        self.assertNotIn(('n6','n7'),{(e['from'],e['to']) for e in evidence['suspect_edges']})
        proposal=build_edge_proposal(graph,evidence)
        score=evaluate_symbol_graph(proposal,labels,image)
        self.assertTrue(score['exact'])
        self.assertTrue(score['flow']['direction_exact'])

    def test_ruled_phone_arc_proposal_matches_reviewed_development_graph(self):
        root=Path(__file__).parent
        image=root/'datasets/phone_holdout_5/anht9.jpg'
        model=root/'results/phone_holdout_5_anht9_edge_evidence/model/symbol_graph.json'
        reviewed=root/'results/phone_holdout_5_anht9_manual_review/graph.json'
        if not all(path.is_file() for path in (image,model,reviewed)):
            self.skipTest('Thiếu ảnh hoặc đồ thị phát triển anht9')
        graph=json.loads(model.read_text(encoding='utf-8'))
        expected=json.loads(reviewed.read_text(encoding='utf-8'))
        proposed=build_edge_proposal(graph,inspect_long_model_edges(image,graph))
        pairs=lambda item:{(edge['from'],edge['to']) for edge in item['edges']}
        self.assertEqual(pairs(proposed),pairs(expected))
        self.assertEqual(proposed['edge_count'],12)

    def test_edge_proposal_is_separate_and_marks_uncertainty(self):
        graph={'nodes':[],'edges':[{'from':'a','to':'b','label':'old'},
                                    {'from':'b','to':'c','label':''}],
               'node_count':3,'edge_count':2}
        audit={'status':'suspect_edges','suspect_edges':[{'from':'a','to':'b'}],
               'proposed_additions':[{'from':'a','to':'c'}]}
        result=build_edge_proposal(graph,audit)
        self.assertEqual({(e['from'],e['to']) for e in result['edges']},
                         {('a','c'),('b','c')})
        self.assertEqual(result['edge_count'],2)
        self.assertEqual(result['edge_proposal']['status'],
                         'automatic_proposal_needs_review')
        self.assertEqual(graph['edges'][0]['label'],'old')

    def test_structural_cv_choice_does_not_start_model(self):
        report = {'review_first':'open_strokes','selection_reason':'Kiểm tra trước',
                  'results':[{'mode':'open_strokes','node_count':5,'edge_count':4}]}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            trial = root/'output'/'trials'/'run1'
            with patch('recognize_auto.compare_image',return_value=(trial,report)), \
                 patch('recognize_auto.recognize_model') as model:
                folder, decision = recognize_auto(root/'photo.png',root/'output')
                model.assert_not_called()
            self.assertEqual(decision['backend'],'geometric')
            self.assertEqual(decision['mode'],'open_strokes')
            self.assertTrue((folder/'decision.json').exists())

    def test_model_fallback_stays_a_review_candidate(self):
        report = {'review_first':None,'selection_reason':'Chưa chọn','results':[]}
        model = {'symbol_graph':{'nodes':[{'id':'a','shape':'oval'},
                                          {'id':'b','shape':'rectangle'},
                                          {'id':'c','shape':'oval'}],
                                 'edges':[{'from':'a','to':'b'},{'from':'b','to':'c'}],
                                 'node_count':3,'edge_count':2,
                                 'collapsed_junctions':[],'warnings':[]}}
        candidate = choose_review_candidate(report,model)
        self.assertEqual(candidate['backend'],'local_model')
        self.assertEqual(candidate['status'],'candidate_review')
        self.assertEqual(candidate['flow_structure']['status'],'passes_simple_rules')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch('recognize_auto.compare_image',return_value=(root/'output'/'trials'/'run1',report)), \
                 patch('recognize_auto.recognize_model',return_value=model):
                folder, decision = recognize_auto(root/'photo.png',root/'output')
            saved = json.loads((folder/'decision.json').read_text())
            self.assertEqual(saved['backend'],'local_model')
            self.assertEqual(saved['symbol_graph'],'model/symbol_graph.json')
            self.assertIn('model/symbol_preview.png',(folder/'index.html').read_text())
            rejected = {'status':'mismatch', 'reference_mode':'standard',
                        'reason':'Khung lệch.'}
            with patch('recognize_auto.compare_image',return_value=(root/'rejected'/'trials'/'run1',report)), \
                 patch('recognize_auto.recognize_model',return_value=model), \
                 patch('recognize_auto.check_visual_alignment',return_value=rejected), \
                 patch('recognize_auto.inspect_long_model_edges') as inspect_edges:
                _, decision = recognize_auto(root/'photo.png',root/'rejected')
            self.assertIsNone(decision['backend'])
            self.assertNotIn('preview', decision)
            self.assertNotIn('result', decision)
            inspect_edges.assert_not_called()

    def test_model_unknown_shapes_require_manual_review(self):
        report = {'review_first':None,'selection_reason':'Chưa chọn','results':[]}
        model = {'symbol_graph':{'nodes':[{'id':'a','shape':'unknown'},
                                          {'id':'b','shape':'unknown'},
                                          {'id':'c','shape':'rectangle'}],
                                 'edges':[{'from':'a','to':'b'},{'from':'b','to':'c'}],
                                 'node_count':3,'edge_count':2,
                                 'collapsed_junctions':[],'warnings':[]}}
        candidate = choose_review_candidate(report,model)
        self.assertEqual(candidate['status'],'needs_manual_review')
        self.assertEqual(candidate['unknown_shape_count'],2)

    def test_model_invalid_branch_requires_manual_review(self):
        report = {'review_first':None,'selection_reason':'Chưa chọn','results':[]}
        model = {'symbol_graph':{'nodes':[{'id':'a','shape':'oval'},
                                          {'id':'b','shape':'diamond'},
                                          {'id':'c','shape':'oval'}],
                                 'edges':[{'from':'a','to':'b'},
                                          {'from':'b','to':'c'}],
                                 'node_count':3,'edge_count':2,
                                 'collapsed_junctions':[],'warnings':[]}}
        candidate = choose_review_candidate(report,model)
        self.assertEqual(candidate['status'],'needs_manual_review')
        self.assertEqual(candidate['flow_structure']['status'],'issues')

    def test_two_cv_modes_expose_misplaced_model_boxes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            nodes = [{'id':i,'bbox':[100,100+i*150,100,80],
                      'center':[150,140+i*150]} for i in range(4)]
            for mode in ('standard','adaptive_close'):
                folder = root/mode
                folder.mkdir()
                (folder/'result.json').write_text(json.dumps({'nodes':nodes}))
            comparison = {'results':[{'mode':mode,'status':'ok'}
                                     for mode in ('standard','adaptive_close')]}
            graph = {'nodes':[{'center':[650,140+i*150]} for i in range(4)]}
            image_path = root/'image.jpg'
            image_path.touch()
            with patch('recognize_auto.read_image',return_value=np.zeros((800,800,3),np.uint8)):
                result = check_visual_alignment(comparison,root,graph,image_path)
            self.assertEqual(result['status'],'mismatch')
            self.assertEqual(result['matched_model_centers'],0)


if __name__ == '__main__':
    unittest.main()
