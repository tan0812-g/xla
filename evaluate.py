"""Đánh giá nhãn độc lập với thứ tự ID phát hiện: python3 evaluate.py."""
import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
from time import perf_counter

import cv2
import networkx as nx
import numpy as np
from main import extract_graph_selected
from photo import prepare_photo, orient_and_crop, transform_point_for_crop
from image_io import read_image
from report_html import write_evaluation_report
from recognition import detect_edge_instances

SHAPES = ('oval', 'rectangle', 'diamond', 'parallelogram', 'start', 'end', 'unknown')


def validate_sample(sample):
    name = sample['image']
    width, height = sample['size']
    if width <= 0 or height <= 0:
        raise ValueError(f'Kích thước ảnh không hợp lệ: {name}')
    ids = set()
    for node in sample['nodes']:
        node_id = node['id']
        center = node['center']
        if not isinstance(node_id, int) or node_id in ids:
            raise ValueError(f'ID nút trùng hoặc không hợp lệ trong {name}: {node_id}')
        if node['shape'] not in SHAPES:
            raise ValueError(f'Loại ký hiệu không hợp lệ trong {name}: {node["shape"]}')
        if len(center) != 2 or not (0 <= center[0] < width and 0 <= center[1] < height):
            raise ValueError(f'Tâm nút nằm ngoài ảnh trong {name}: {center}')
        ids.add(node_id)
    edges = set()
    for edge in sample['edges']:
        if len(edge) != 2 or edge[0] not in ids or edge[1] not in ids or edge[0] == edge[1]:
            raise ValueError(f'Cạnh không hợp lệ trong {name}: {edge}')
        normalized = tuple(sorted(edge))
        if normalized in edges:
            raise ValueError(f'Cạnh trùng trong {name}: {edge}')
        edges.add(normalized)
    if 'edge_instances' in sample:
        for edge in sample['edge_instances']:
            if len(edge) != 2 or edge[0] not in ids or edge[1] not in ids:
                raise ValueError(f'Cạnh bội không hợp lệ trong {name}: {edge}')
    if 'directed_edges' in sample:
        oriented = set()
        for edge in sample['directed_edges']:
            if len(edge) != 2 or tuple(sorted(edge)) not in edges:
                raise ValueError(f'Hướng cạnh không thuộc danh sách cạnh trong {name}: {edge}')
            undirected = tuple(sorted(edge))
            if undirected in oriented:
                raise ValueError(f'Hướng cạnh bị lặp hoặc mâu thuẫn trong {name}: {edge}')
            oriented.add(undirected)
    if 'flow_edges' in sample:
        seen = set()
        for edge in sample['flow_edges']:
            if (not isinstance(edge, list) or len(edge) != 2 or
                    edge[0] not in ids or edge[1] not in ids or
                    tuple(sorted(edge)) not in edges):
                raise ValueError(f'Cung lưu đồ không thuộc danh sách cạnh trong {name}: {edge}')
            pair = tuple(edge)
            if pair in seen:
                raise ValueError(f'Cung lưu đồ bị lặp trong {name}: {edge}')
            seen.add(pair)


def validate_dataset(data):
    """Kiểm tra toàn bộ nhãn trước khi đọc ảnh hoặc xuất báo cáo."""
    if not data.get('samples'):
        raise ValueError('File nhãn chưa có ảnh để đánh giá.')
    pending = [sample['image'] for sample in data['samples'] if sample.get('labeled') is False]
    if pending:
        raise ValueError('Ảnh chưa gán nhãn: ' + ', '.join(pending) + '. Điền nodes, edges rồi đặt labeled=true.')
    for sample in data['samples']:
        validate_sample(sample)


def match_nodes(nodes, truth, tolerance):
    # Ghép một-một theo khoảng cách tâm, tối đa số cặp rồi tối thiểu khoảng cách.
    candidates = nx.Graph()
    for p in nodes:
        for t in truth['nodes']:
            distance = math.dist(p['center'], t['center'])
            if distance <= tolerance:
                candidates.add_edge(('p',p['id']),('t',t['id']),weight=-distance)
    pairs = nx.max_weight_matching(candidates,maxcardinality=True)
    mapping = {}
    for a,b in pairs:
        if a[0] == 't':
            a,b = b,a
        mapping[a[1]] = b[1]
    return mapping


def score(nodes, edges, truth, tolerance):
    mapping = match_nodes(nodes, truth, tolerance)
    expected = {n['id']:n for n in truth['nodes']}
    correct = sum(p['shape']==expected[mapping[p['id']]]['shape'] for p in nodes if p['id'] in mapping)
    target_edges = {tuple(sorted(e)) for e in truth['edges']}
    predicted_edges = {tuple(sorted(e)) for e in edges}
    edge_tp = sum(tuple(sorted((mapping[a],mapping[b]))) in target_edges for a,b in predicted_edges if a in mapping and b in mapping)
    matched = len(mapping)
    topology_exact = (matched == len(nodes) == len(expected) and
                      edge_tp == len(predicted_edges) == len(target_edges))
    exact = topology_exact and correct == matched
    return dict(expected_nodes=len(expected),predicted_nodes=len(nodes),matched_nodes=matched,
                correct_types=correct,expected_edges=len(target_edges),predicted_edges=len(predicted_edges),
                correct_edges=edge_tp,topology_exact=topology_exact,exact=exact)


def score_directions(nodes, oriented_edges, truth, tolerance):
    """Chỉ tính hướng với ảnh có directed_edges; unknown không là hướng dự đoán."""
    if 'directed_edges' not in truth:
        return dict(direction_labeled=False, expected_directions=None, predicted_directions=None,
                    correct_directions=None, wrong_directions=None, direction_exact=None)
    mapping = match_nodes(nodes, truth, tolerance)
    expected = {tuple(edge) for edge in truth['directed_edges']}
    known = [edge for edge in oriented_edges if edge['direction'] == 'arrowhead']
    predicted = {tuple(mapping.get(edge[key]) for key in ('from', 'to'))
                 for edge in known if edge['from'] in mapping and edge['to'] in mapping}
    correct = len(predicted & expected)
    return dict(direction_labeled=True, expected_directions=len(expected), predicted_directions=len(known),
                correct_directions=correct, wrong_directions=len(known)-correct,
                direction_exact=predicted == expected and len(known) == len(predicted))


def score_flow_edges(nodes, predicted_edges, truth, tolerance):
    """Score directed flow arcs, including both directions of the same node pair."""
    mapping = match_nodes(nodes, truth, tolerance)
    expected = {tuple(edge) for edge in truth['flow_edges']}
    predicted = {(mapping[edge['from']], mapping[edge['to']])
                 for edge in predicted_edges
                 if edge['from'] in mapping and edge['to'] in mapping}
    correct = len(predicted & expected)
    return dict(direction_labeled=True, expected_directions=len(expected),
                predicted_directions=len(predicted_edges), correct_directions=correct,
                wrong_directions=len(predicted_edges)-correct,
                direction_exact=predicted == expected and len(predicted_edges) == len(predicted))


def diagnose_flow_edges(nodes, predicted_edges, truth, tolerance):
    """Report missing and extra flow arcs, preserving both directions of a pair."""
    if 'flow_edges' not in truth:
        return []
    mapping = match_nodes(nodes, truth, tolerance)
    inverse = {truth_id: predicted_id for predicted_id, truth_id in mapping.items()}
    predicted = {(edge['from'], edge['to']) for edge in predicted_edges}
    expected = {tuple(edge) for edge in truth['flow_edges']}
    details = []
    for source, target in truth['flow_edges']:
        a, b = inverse.get(source), inverse.get(target)
        status = ('unmatched_node' if a is None or b is None else
                  'correct' if (a,b) in predicted else
                  'reversed' if (b,a) in predicted else 'missing_graph_edge')
        details.append(dict(true_source=source, true_target=target,
                            predicted_source=a, predicted_target=b, status=status))
    seen = set()
    for edge in predicted_edges:
        a, b = edge['from'], edge['to']
        translated = (mapping.get(a), mapping.get(b))
        if (a,b) in seen:
            status = 'extra_duplicate'
        elif None in translated:
            status = 'extra_unmatched_node'
        elif translated not in expected:
            status = 'extra_reversed' if translated[::-1] in expected else 'extra_predicted'
        else:
            status = None
        seen.add((a,b))
        if status:
            details.append(dict(true_source=translated[0], true_target=translated[1],
                                predicted_source=a, predicted_target=b, status=status))
    return details


def score_edge_instances(nodes, binary, truth, tolerance):
    """Đếm từng cạnh, kể cả cạnh song song và vòng tự nối, sau khi ghép nút."""
    if 'edge_instances' not in truth:
        return dict(edge_instances_labeled=False, expected_edge_instances=None,
                    predicted_edge_instances=None, correct_edge_instances=None,
                    edge_instances_exact=None)
    mapping = match_nodes(nodes, truth, tolerance)
    detected = detect_edge_instances(nodes, binary)
    expected = Counter(tuple(sorted(edge)) for edge in truth['edge_instances'])
    predicted = Counter(tuple(sorted((mapping[edge['source']], mapping[edge['target']])))
                        for edge in detected if edge['source'] in mapping and edge['target'] in mapping)
    correct = sum(min(count, expected[pair]) for pair, count in predicted.items())
    return dict(edge_instances_labeled=True, expected_edge_instances=sum(expected.values()),
                predicted_edge_instances=len(detected), correct_edge_instances=correct,
                edge_instances_exact=correct == len(detected) == sum(expected.values()))


def diagnose_directions(nodes, oriented_edges, truth, tolerance):
    """Cho biết số phận từng cạnh có nhãn hướng sau khi ghép nút theo tâm."""
    if 'directed_edges' not in truth:
        return []
    inverse = {truth_id: predicted_id for predicted_id, truth_id in match_nodes(nodes, truth, tolerance).items()}
    by_pair = {frozenset((edge['from'], edge['to'])): edge for edge in oriented_edges}
    details = []
    for source, target in truth['directed_edges']:
        predicted_source = inverse.get(source)
        predicted_target = inverse.get(target)
        if predicted_source is None or predicted_target is None:
            status = 'unmatched_node'
        else:
            edge = by_pair.get(frozenset((predicted_source, predicted_target)))
            if edge is None:
                status = 'missing_graph_edge'
            elif edge['direction'] != 'arrowhead':
                status = 'unknown'
            elif (edge['from'], edge['to']) == (predicted_source, predicted_target):
                status = 'correct'
            else:
                status = 'reversed'
        details.append(dict(true_source=source, true_target=target,
                            predicted_source=predicted_source, predicted_target=predicted_target,
                            status=status))
    return details


def shape_confusion_counts(nodes, truth, tolerance):
    """Hàng là nhãn đúng, cột là dự đoán; extra/missed cho nút không ghép được."""
    mapping = match_nodes(nodes, truth, tolerance)
    expected = {node['id']: node for node in truth['nodes']}
    counts = {shape: {pred: 0 for pred in (*SHAPES, 'missed')} for shape in (*SHAPES, 'extra')}
    matched_truth = set(mapping.values())
    for node in nodes:
        actual = expected[mapping[node['id']]]['shape'] if node['id'] in mapping else 'extra'
        counts[actual][node['shape']] += 1
    for node in truth['nodes']:
        if node['id'] not in matched_truth:
            counts[node['shape']]['missed'] += 1
    return counts


def diagnose_nodes(nodes, truth, tolerance):
    """Liệt kê nút bỏ sót, nút thừa và nút ghép đúng tâm nhưng sai loại."""
    mapping = match_nodes(nodes, truth, tolerance)
    expected = {node['id']: node for node in truth['nodes']}
    details = []
    for node in nodes:
        target = expected.get(mapping.get(node['id']))
        status = ('extra' if target is None else
                  'correct' if node['shape'] == target['shape'] else 'wrong_type')
        details.append(dict(true_id=target['id'] if target else None,
                            predicted_id=node['id'],
                            true_shape=target['shape'] if target else None,
                            predicted_shape=node['shape'],
                            true_center=target['center'] if target else None,
                            predicted_center=node['center'], status=status))
    for node in truth['nodes']:
        if node['id'] not in mapping.values():
            details.append(dict(true_id=node['id'], predicted_id=None,
                                true_shape=node['shape'], predicted_shape=None,
                                true_center=node['center'], predicted_center=None,
                                status='missed'))
    return details


def evaluate(labels, output, *, uml=False, er=False, graph_mode=False,
             adaptive=False, close_gaps=False, infer_topology=False,
             only_images=None, open_strokes=False, photo=False, remove_rules=False,
             hybrid_strokes=False, auto_preprocess=False,
             rotate=0, crop=None, er_basic_structure=False, blue_ink=False,
             blue_ink_saturation=14):
    if infer_topology and not uml:
        raise ValueError('--infer-topology chỉ dùng cùng --uml.')
    if open_strokes and not uml:
        raise ValueError('--open-strokes chỉ dùng cùng --uml.')
    if hybrid_strokes and not uml:
        raise ValueError('--hybrid-strokes chỉ dùng cùng --uml.')
    if hybrid_strokes and open_strokes:
        raise ValueError('--hybrid-strokes và --open-strokes là hai chế độ loại trừ nhau.')
    if remove_rules and not photo:
        raise ValueError('--remove-rules chỉ dùng cùng --photo.')
    if blue_ink and not photo:
        raise ValueError('--blue-ink chỉ dùng cùng --photo.')
    if blue_ink_saturation != 14 and not blue_ink:
        raise ValueError('--blue-ink-saturation cần dùng cùng --blue-ink.')
    if er_basic_structure and not er:
        raise ValueError('--er-basic-structure chỉ dùng cùng --er.')
    if (rotate or crop is not None) and not photo:
        raise ValueError('--rotate và --crop chỉ dùng cùng --photo.')
    if auto_preprocess and (not uml or adaptive or close_gaps or open_strokes):
        raise ValueError('--auto-preprocess chỉ dùng với --uml, không dùng cùng --adaptive, --close-gaps hoặc --open-strokes.')
    data = json.loads(labels.read_text(encoding='utf-8'))
    if only_images:
        wanted=set(only_images)
        available={sample['image'] for sample in data.get('samples',[])}
        missing=wanted-available
        if missing:
            raise ValueError('Ảnh không có trong nhãn: '+', '.join(sorted(missing)))
        data['samples']=[sample for sample in data['samples'] if sample['image'] in wanted]
    validate_dataset(data)
    if any('flow_edges' in sample for sample in data['samples']) and not infer_topology:
        raise ValueError('Nhãn flow_edges cần chế độ --uml --infer-topology.')
    if not graph_mode and any('edge_instances' in sample for sample in data['samples']):
        raise ValueError('Nhãn edge_instances cần chế độ --graph.')
    rows = []
    direction_diagnostics = []
    flow_direction_diagnostics = []
    node_diagnostics = []
    confusion = {shape: {pred: 0 for pred in (*SHAPES, 'missed')} for shape in (*SHAPES, 'extra')}
    for sample in data['samples']:
        image_path = labels.parent/sample['image']
        image = read_image(image_path)
        if list(image.shape[1::-1]) != sample['size']:
            raise ValueError(f'Kích thước ảnh không khớp nhãn: {image_path}')
        start=perf_counter()
        photo_info = None
        if photo:
            source_size = list(image.shape[1::-1])
            image = orient_and_crop(image, rotate, crop)
            image, photo_info = prepare_photo(image, remove_rules=remove_rules,
                                              blue_ink=blue_ink,
                                              blue_ink_saturation=blue_ink_saturation)
            if photo_info['page_corners'] is not None:
                original_width, original_height = photo_info['page_size_before_resize']
                transform = cv2.getPerspectiveTransform(
                    np.float32(photo_info['page_corners']),
                    np.float32([[0, 0], [original_width-1, 0],
                                [original_width-1, original_height-1], [0, original_height-1]]))
            else:
                transform = None
            transformed_nodes = []
            scale_x, scale_y = photo_info['resize_scale']
            for node in sample['nodes']:
                oriented_center = transform_point_for_crop(node['center'], source_size, rotate, crop)
                center = np.float32([[oriented_center]])
                if transform is not None:
                    center = cv2.perspectiveTransform(center, transform)
                x, y = center[0, 0]
                transformed_nodes.append(dict(node, center=[float(x*scale_x), float(y*scale_y)]))
            sample = dict(sample, size=photo_info['size'], nodes=transformed_nodes)
        binary,nodes,graph,all_edges,auto_info=extract_graph_selected(image,uml=uml,er=er,
                                                   graph_mode=graph_mode,adaptive=adaptive,
                                                   close_gaps=close_gaps,
                                                   infer_topology=infer_topology,
                                                   open_strokes=open_strokes,
                                                   hybrid_strokes=hybrid_strokes,
                                                   ruled_photo=bool(photo_info and photo_info['ruled_lines_removed']),
                                                   er_basic_structure=er_basic_structure,
                                                   blue_ink=blue_ink,
                                                   weak_top_oval=photo_info.get('blue_ink_top_oval_proposal') if photo_info else None,
                                                   auto_preprocess=auto_preprocess)
        oriented=all_edges if 'directed_edges' in sample else []
        inferred=[dict(edge,**{'from':edge['inferred_from'],'to':edge['inferred_to'],'direction':'arrowhead'})
                  for edge in all_edges if 'inferred_from' in edge] if 'directed_edges' in sample or 'flow_edges' in sample else []
        flow_edges=[{'from':edge.get('flow_from',edge['from']),
                     'to':edge.get('flow_to',edge['to']),
                     'direction':'arrowhead' if 'flow_from' in edge else 'unknown'}
                    for edge in all_edges] if infer_topology and ('directed_edges' in sample or 'flow_edges' in sample) else []
        if 'flow_edges' in sample:
            flow_edges.extend({'from':wire['from'],'to':wire['to'],'direction':'arrowhead'}
                              for wire in graph.graph.get('return_wires', []))
        elapsed=(perf_counter()-start)*1000
        tolerance=min(sample['size'])*0.02
        graph_pairs = {tuple(sorted(edge)) for edge in graph.edges()}
        graph_pairs.update(tuple(sorted((wire['from'], wire['to'])))
                           for wire in graph.graph.get('return_wires', []))
        row=score(nodes,graph_pairs,sample,tolerance)
        directed_row=score_directions(nodes,oriented,sample,tolerance)
        inferred_row=(score_flow_edges(nodes,inferred,sample,tolerance)
                      if 'flow_edges' in sample else
                      score_directions(nodes,inferred,sample,tolerance))
        flow_row=(score_flow_edges(nodes,[edge for edge in flow_edges
                                          if edge['direction'] == 'arrowhead'],sample,tolerance)
                  if 'flow_edges' in sample else
                  score_directions(nodes,flow_edges,sample,tolerance) if infer_topology else None)
        instance_row=score_edge_instances(nodes,binary,sample,tolerance) if graph_mode else dict(
            edge_instances_labeled=False, expected_edge_instances=None,
            predicted_edge_instances=None, correct_edge_instances=None, edge_instances_exact=None)
        for detail in diagnose_directions(nodes,oriented,sample,tolerance):
            direction_diagnostics.append(dict(image=sample['image'],**detail))
        if infer_topology:
            details = (diagnose_flow_edges(nodes,[edge for edge in flow_edges
                                                  if edge['direction'] == 'arrowhead'],sample,tolerance)
                       if 'flow_edges' in sample else
                       diagnose_directions(nodes,flow_edges,sample,tolerance))
            for detail in details:
                flow_direction_diagnostics.append(dict(image=sample['image'],**detail))
        for detail in diagnose_nodes(nodes,sample,tolerance):
            node_diagnostics.append(dict(image=sample['image'],**detail))
        sample_confusion=shape_confusion_counts(nodes,sample,tolerance)
        for actual, predictions in sample_confusion.items():
            for predicted, count in predictions.items():
                confusion[actual][predicted] += count
        rows.append(dict(image=sample['image'],**row,**directed_row,**instance_row,
                         selected_preprocessing=auto_info['selected'],
                         auto_candidate_tried=auto_info['tried'],
                         page_rectified=photo_info['page_rectified'] if photo_info else None,
                         lighting_corrected=photo_info['lighting_corrected'] if photo_info else None,
                         background_spread=photo_info['background_spread'] if photo_info else None,
                         ruled_paper=photo_info['ruled_paper'] if photo_info else None,
                         ruled_lines_removed=photo_info['ruled_lines_removed'] if photo_info else None,
                         topology_visual_conflicts=sum(
                             edge.get('direction_basis') == 'graph_topology' and
                             edge['direction'] == 'arrowhead' and
                             (edge['from'],edge['to']) != (edge['inferred_from'],edge['inferred_to'])
                             for edge in all_edges),
                         inferred_predicted_directions=inferred_row['predicted_directions'],
                         inferred_expected_directions=inferred_row['expected_directions'],
                         inferred_correct_directions=inferred_row['correct_directions'],
                         inferred_direction_exact=inferred_row['direction_exact'],
                         flow_predicted_directions=flow_row['predicted_directions'] if flow_row else None,
                         flow_expected_directions=flow_row['expected_directions'] if flow_row else None,
                         flow_correct_directions=flow_row['correct_directions'] if flow_row else None,
                         flow_direction_exact=flow_row['direction_exact'] if flow_row else None,
                         flow_edges_labeled='flow_edges' in sample,
                         processing_ms=round(elapsed,2)))
    totals={key:sum(row[key] for row in rows) for key in ['expected_nodes','predicted_nodes','matched_nodes','correct_types','expected_edges','predicted_edges','correct_edges']}
    def ratio(a,b):
        return totals[a]/totals[b] if totals[b] else None
    summary=dict(images=len(rows),exact_graphs=sum(row['exact'] for row in rows),
                 topology_exact_graphs=sum(row['topology_exact'] for row in rows),
                 node_precision=ratio('matched_nodes','predicted_nodes'),node_recall=ratio('matched_nodes','expected_nodes'),
                 type_accuracy_on_matched=ratio('correct_types','matched_nodes'),edge_precision=ratio('correct_edges','predicted_edges'),edge_recall=ratio('correct_edges','expected_edges'))
    instance_rows=[row for row in rows if row['edge_instances_labeled']]
    instance_expected=sum(row['expected_edge_instances'] for row in instance_rows)
    instance_predicted=sum(row['predicted_edge_instances'] for row in instance_rows)
    instance_correct=sum(row['correct_edge_instances'] for row in instance_rows)
    summary.update(multigraph_labeled_images=len(instance_rows),
                   multigraph_exact_images=sum(row['edge_instances_exact'] for row in instance_rows),
                   edge_instance_expected=instance_expected,
                   edge_instance_predicted=instance_predicted,
                   edge_instance_correct=instance_correct,
                   edge_instance_precision=instance_correct/instance_predicted if instance_predicted else None,
                   edge_instance_recall=instance_correct/instance_expected if instance_expected else None)
    labeled_rows=[row for row in rows if row['direction_labeled']]
    correct_directions=sum(row['correct_directions'] for row in labeled_rows)
    predicted_directions=sum(row['predicted_directions'] for row in labeled_rows)
    expected_directions=sum(row['expected_directions'] for row in labeled_rows)
    summary.update(direction_labeled_images=len(labeled_rows),
                   direction_exact_images=sum(row['direction_exact'] for row in labeled_rows),
                   direction_expected_edges=expected_directions,
                   direction_predicted_edges=predicted_directions,
                   direction_correct_edges=correct_directions,
                   direction_wrong_edges=predicted_directions-correct_directions,
                   direction_precision=correct_directions/predicted_directions if predicted_directions else None,
                   direction_recall=correct_directions/expected_directions if expected_directions else None)
    inferred_rows=[row for row in rows if row['direction_labeled'] or row['flow_edges_labeled']]
    inferred_pred=sum(row.get('inferred_predicted_directions') or 0 for row in inferred_rows)
    inferred_correct=sum(row.get('inferred_correct_directions') or 0 for row in inferred_rows)
    inferred_expected=sum(row.get('inferred_expected_directions') or 0 for row in inferred_rows)
    summary.update(topology_inferred_edges=inferred_pred,topology_inferred_correct=inferred_correct,
                   topology_visual_conflicts=sum(row['topology_visual_conflicts'] for row in rows),
                   topology_inference_precision=inferred_correct/inferred_pred if inferred_pred else None,
                   topology_inference_recall=inferred_correct/inferred_expected if inferred_expected else None)
    flow_rows=[row for row in rows if infer_topology and
               (row['direction_labeled'] or row['flow_edges_labeled'])]
    flow_predicted=sum(row['flow_predicted_directions'] for row in flow_rows)
    flow_correct=sum(row['flow_correct_directions'] for row in flow_rows)
    flow_expected=sum(row['flow_expected_directions'] for row in flow_rows)
    summary.update(flow_hypothesis_labeled_images=len(flow_rows),
                   flow_hypothesis_exact_images=sum(row['flow_direction_exact'] for row in flow_rows),
                   flow_hypothesis_expected_edges=flow_expected,
                   flow_hypothesis_predicted_edges=flow_predicted,
                   flow_hypothesis_correct_edges=flow_correct,
                   flow_hypothesis_wrong_edges=flow_predicted-flow_correct,
                   flow_hypothesis_precision=flow_correct/flow_predicted if flow_predicted else None,
                   flow_hypothesis_recall=flow_correct/flow_expected if flow_expected else None)
    output.mkdir(parents=True,exist_ok=True)
    report=dict(dataset_note=data.get('description',''),matching='Maximum-cardinality, minimum-distance center matching; tolerance 2% of shorter image side. Undirected edges.',summary=summary,totals=totals,shape_confusion=confusion,samples=rows,direction_diagnostics=direction_diagnostics,flow_direction_diagnostics=flow_direction_diagnostics,node_diagnostics=node_diagnostics)
    report['recognition_mode']='graph' if graph_mode else 'er' if er else 'uml' if uml else 'simple'
    report['preprocessing_mode']='auto' if auto_preprocess else 'adaptive' if adaptive else 'otsu'
    report['auto_preprocessing']=auto_preprocess
    report['gap_closing']=close_gaps
    report['open_strokes']=open_strokes
    report['hybrid_strokes']=hybrid_strokes
    report['photo_preprocessing']=photo
    report['remove_rules']=remove_rules
    report['blue_ink']=blue_ink
    report['blue_ink_saturation']=blue_ink_saturation if blue_ink else None
    report['er_basic_structure']=er_basic_structure
    report['topology_inference_requested']=infer_topology
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    if rows:
        with (output/'samples.csv').open('w',encoding='utf-8-sig',newline='') as file:
            writer=csv.DictWriter(file,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    with (output/'shape_confusion.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.writer(file)
        writer.writerow(['Nhãn đúng / Dự đoán', *SHAPES, 'missed'])
        for actual in (*SHAPES, 'extra'):
            writer.writerow([actual, *(confusion[actual][pred] for pred in (*SHAPES, 'missed'))])
    with (output/'direction_diagnostics.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=['image','true_source','true_target',
                                                'predicted_source','predicted_target','status'])
        writer.writeheader()
        writer.writerows(direction_diagnostics)
    if infer_topology:
        with (output/'flow_direction_diagnostics.csv').open('w',encoding='utf-8-sig',newline='') as file:
            writer=csv.DictWriter(file,fieldnames=['image','true_source','true_target',
                                                    'predicted_source','predicted_target','status'])
            writer.writeheader()
            writer.writerows(flow_direction_diagnostics)
    with (output/'node_diagnostics.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=['image','true_id','predicted_id','true_shape',
                                                'predicted_shape','true_center','predicted_center','status'])
        writer.writeheader()
        writer.writerows(node_diagnostics)
    write_evaluation_report(report, output)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    print(f'Báo cáo: {output}')
    return report


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description='Đánh giá vị trí, loại nút và cạnh theo nhãn chuẩn.')
    parser.add_argument('--labels',type=Path,default=Path(__file__).with_name('sample_labels.json'))
    parser.add_argument('--output',type=Path,default=Path('results/evaluation'))
    parser.add_argument('--uml',action='store_true')
    parser.add_argument('--er',action='store_true')
    parser.add_argument('--er-basic-structure',action='store_true',
                        help='Lọc cạnh oval–oval và oval–hình thoi của sơ đồ ER cơ bản')
    parser.add_argument('--graph',action='store_true')
    parser.add_argument('--adaptive',action='store_true',help='Dùng ngưỡng thích nghi cho nét mảnh')
    parser.add_argument('--auto-preprocess',action='store_true',help='Thử ngưỡng thích nghi và nối khe hở khi đồ thị UML ban đầu quá rời rạc')
    parser.add_argument('--close-gaps',action='store_true',help='Nối khe hở nhỏ trên viền ký hiệu')
    parser.add_argument('--open-strokes',action='store_true',help='Dò ký hiệu nét hở bằng mẫu hình học')
    parser.add_argument('--hybrid-strokes',action='store_true',help='Thử bổ sung khung chữ nhật nét hở vào kết quả UML')
    parser.add_argument('--photo',action='store_true',help='Nắn trang ảnh gốc và đổi tọa độ nhãn trước khi đánh giá')
    parser.add_argument('--rotate',type=int,choices=(0,90,180,270),default=0,
                        help='Xoay ảnh theo chiều kim đồng hồ trước khi tìm trang (độ)')
    parser.add_argument('--crop',type=int,nargs=4,metavar=('X','Y','RONG','CAO'),
                        help='Cắt vùng ảnh sau xoay; nhãn vẫn ở tọa độ ảnh gốc')
    parser.add_argument('--remove-rules',action='store_true',help='Thử giảm dòng kẻ ngang trên ảnh giấy có dòng')
    parser.add_argument('--blue-ink',action='store_true',help='Tách nét bút xanh/tím khỏi giấy ô ly nhạt')
    parser.add_argument('--blue-ink-saturation',type=int,default=14,
                        help='Ngưỡng bão hòa bút xanh (8–80); tăng khi lưới ô ly còn đậm')
    parser.add_argument('--infer-topology',action='store_true',help='Thử suy luận hướng UML từ cấu trúc đồ thị')
    parser.add_argument('--only',action='append',metavar='IMAGE',help='Chỉ đánh giá ảnh có tên này; có thể dùng nhiều lần')
    args=parser.parse_args()
    evaluate(args.labels,args.output,uml=args.uml,er=args.er,
             graph_mode=args.graph,adaptive=args.adaptive,close_gaps=args.close_gaps,
             infer_topology=args.infer_topology,only_images=args.only,
             open_strokes=args.open_strokes,photo=args.photo,remove_rules=args.remove_rules,
             hybrid_strokes=args.hybrid_strokes,auto_preprocess=args.auto_preprocess,
             rotate=args.rotate,crop=tuple(args.crop) if args.crop is not None else None,
             er_basic_structure=args.er_basic_structure,blue_ink=args.blue_ink,
             blue_ink_saturation=args.blue_ink_saturation)
