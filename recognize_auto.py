"""Choose a reviewable diagram hypothesis for a new phone image."""
import argparse
from html import escape
import json
import math
from pathlib import Path
import uuid

import cv2
import networkx as nx
import numpy as np

from graph_analysis import check_simple_flowchart
from blue_ink_geometry import detect_blue_rectangles, recognize_blue_graph
from image_io import read_image
from try_new_image import MODES, compare_image
from vlm_recognize import draw_symbol_preview, evaluate_symbol_graph, recognize as recognize_model


AUTO_STATUS_LABELS = {
    'flow_detected': 'Đã nhận dạng lưu đồ',
    'candidate_review': 'Ứng viên cần kiểm tra',
    'needs_manual_review': 'Cần xem lại nhận dạng',
    'structure_warning': 'Có cảnh báo cấu trúc lưu đồ',
}


def inspect_model_flow(symbol_graph):
    nodes = symbol_graph['nodes']
    edges = symbol_graph['edges']
    if not nodes or not edges:
        return {'status':'not_checked','issues':['Không có đủ nút và cung.']}
    undirected, directed = nx.Graph(),nx.DiGraph()
    for node in nodes:
        undirected.add_node(node['id'],shape=node['shape'])
        directed.add_node(node['id'])
    for edge in edges:
        undirected.add_edge(edge['from'],edge['to'])
        directed.add_edge(edge['from'],edge['to'])
    return check_simple_flowchart(undirected,directed,True)


def count_matching_centers(first, second, tolerance):
    """Count one-to-one matches so a single box cannot support several symbols."""
    matches = nx.Graph()
    for i, center in enumerate(first):
        for j, candidate in enumerate(second):
            if math.dist(center, candidate) < tolerance:
                matches.add_edge(('reference', i), ('candidate', j))
    return len(nx.max_weight_matching(matches, maxcardinality=True))


def check_visual_alignment(comparison, trial_dir, symbol_graph, image_path):
    """Check model centers against stable, sizeable CV outlines when available."""
    if not image_path.exists():
        return {'status':'unverified','reason':'Không có ảnh để đối chiếu.'}
    height,width = read_image(image_path).shape[:2]
    short = min(width,height)
    candidates = []
    for row in comparison['results']:
        if row['status'] != 'ok':
            continue
        path = trial_dir/row['mode']/'result.json'
        if not path.exists():
            continue
        result = json.loads(path.read_text(encoding='utf-8'))
        nodes = result['nodes']
        photo_info=result.get('photo_preprocessing') or {}
        if photo_info.get('input_rotation_degrees') or photo_info.get('input_crop'):
            continue
        if photo_info.get('page_rectified'):
            corners=np.asarray(photo_info['page_corners'],np.float32)
            page_width,page_height=photo_info['page_size_before_resize']
            target=np.asarray([[0,0],[page_width-1,0],
                               [page_width-1,page_height-1],[0,page_height-1]],np.float32)
            inverse=cv2.getPerspectiveTransform(target,corners)
            sx,sy=photo_info['resize_scale']
            centers=np.asarray([[node['center'][0]/sx,node['center'][1]/sy]
                                for node in nodes],np.float32).reshape(-1,1,2)
            original=cv2.perspectiveTransform(centers,inverse).reshape(-1,2)
            nodes=[dict(node,center=point.tolist()) for node,point in zip(nodes,original)]
        nodes = [node for node in nodes
                 if node['bbox'][2] >= short*.03 and node['bbox'][3] >= short*.03]
        if 3 <= len(nodes) <= 24:
            candidates.append((row['mode'], [node['center'] for node in nodes]))
    model_centers = [node['center'] for node in symbol_graph['nodes']]
    for mode,reference in candidates:
        corroborating = any(
            count_matching_centers(reference, other, short*.025)
            >= max(len(reference), len(other))*.75
            for other_mode,other in candidates if other_mode != mode)
        if not corroborating:
            continue
        matched = count_matching_centers(reference, model_centers, short*.04)
        return {'status':'aligned' if matched >= len(reference)*.5 else 'mismatch',
                'reference_mode':mode,'reference_nodes':len(reference),
                'matched_model_centers':matched,
                'reason':'Đối chiếu tâm với khung lớn được ít nhất hai chế độ hình học tìm thấy.'}
    # Colored ink can expose a few strong outlines even when the full graph
    # extractor cannot separate arrows from symbols.
    blue_rectangles=detect_blue_rectangles(read_image(image_path))
    if len(blue_rectangles)>=3:
        model_rectangles=[node for node in symbol_graph['nodes']
                          if node['shape']=='rectangle']
        centers = [[x+w/2, y+h/2] for x, y, w, h in
                   (box['bbox'] for box in blue_rectangles)]
        matched = count_matching_centers(centers, [node['center'] for node in model_rectangles],
                                         short*.05)
        return {'status':'mismatch' if matched<len(blue_rectangles)*.5 else 'aligned',
                'reference_mode':'blue_ink_rectangles',
                'reference_nodes':len(blue_rectangles),
                'matched_model_centers':matched,
                'reference_boxes':blue_rectangles,
                'reason':'Đối chiếu các viền chữ nhật mực xanh với hộp mô hình.'}
    return {'status':'unverified',
            'blue_ink_rectangles':blue_rectangles,
            'reason':'Chưa có đủ khung ký hiệu độc lập để đối chiếu vị trí.'}


def check_colored_background(image_path, trial_dir, comparison):
    """Reject a CV candidate whose nodes mostly lie on vivid scenery outside paper."""
    mode=comparison.get('review_first')
    if not mode:
        return {'status':'not_checked'}
    path=trial_dir/mode/'result.json'
    if not path.exists() or not image_path.exists():
        return {'status':'not_checked'}
    result=json.loads(path.read_text(encoding='utf-8'))
    if (result.get('photo_preprocessing') or {}).get('page_rectified'):
        return {'status':'not_checked'}
    nodes=result['nodes']
    if not nodes:
        return {'status':'not_checked'}
    image=read_image(image_path)
    saturation=cv2.cvtColor(image,cv2.COLOR_BGR2HSV)[:,:,1]
    height,width=saturation.shape
    vivid = 0
    padding = max(3, round(min(height, width)*.008))
    for node in nodes:
        x, y, w, h = node['bbox']
        left, top = max(0, x-padding), max(0, y-padding)
        right, bottom = min(width, x+w+padding), min(height, y+h+padding)
        surrounding = np.concatenate((
            saturation[top:y, left:right].ravel(),
            saturation[y+h:bottom, left:right].ravel(),
            saturation[y:y+h, left:x].ravel(),
            saturation[y:y+h, x+w:right].ravel(),
        ))
        if surrounding.size and np.mean(surrounding > 100) > .6:
            vivid += 1
    fraction=vivid/len(nodes)
    return {'status':'outside_paper' if fraction>.6 else 'plausible',
            'vivid_node_fraction':float(round(fraction,3)),'mode':mode}


def same_graph_geometry(reference, other, tolerance):
    """Compare symbol positions, types and undirected pairs between runs."""
    nodes = reference['nodes']
    if len(other['nodes']) != len(nodes) or len(other['edges']) != len(reference['edges']):
        return False
    unused = {node['id'] for node in nodes}
    mapping = {}
    for node in other['nodes']:
        matches = sorted((math.dist(node['center'], peer['center']), peer['id'])
                         for peer in nodes if peer['id'] in unused
                         and peer['shape'] == node['shape'])
        if not matches or matches[0][0] > tolerance:
            return False
        mapping[node['id']] = matches[0][1]
        unused.remove(matches[0][1])
    pairs = {frozenset((edge['from'], edge['to'])) for edge in reference['edges']}
    remapped = {frozenset((mapping[edge['from']], mapping[edge['to']]))
                for edge in other['edges']}
    return pairs == remapped


def choose_agreeing_geometry(image_path, trial_dir, comparison):
    """Resolve ties when two different detectors find the same connected graph."""
    if not Path(image_path).is_file():
        return None
    tolerance = min(read_image(image_path).shape[:2])*.025
    candidates = []
    for row in comparison['results']:
        if (row['mode'] not in ('standard', 'open_strokes', 'adaptive_close', 'native_adaptive', 'native_standard')
                or row['status'] != 'ok' or not row['connected']
                or not 3 <= row['node_count'] <= 24 or row['edge_count'] < row['node_count']-1):
            continue
        result = json.loads((trial_dir / row['mode'] / 'result.json').read_text(encoding='utf-8'))
        candidates.append((row, result))
    agreeing = [row for row, result in candidates
                if any(row is not peer and same_graph_geometry(result, other, tolerance)
                       for peer, other in candidates)]
    if not agreeing:
        return None
    return max(agreeing, key=lambda row: (row['flow_complete'], row['visual_directions']))['mode']


def native_recovers_linear_symbols(image_path, trial_dir, comparison):
    """Accept added symbols when the original chain survives in the same order."""
    if not Path(image_path).is_file():
        return False
    rows = {row['mode']: row for row in comparison['results']}
    standard = rows.get('standard', {})
    native = rows.get('native_adaptive', {})
    if not (standard.get('connected') and native.get('connected') and native.get('flow_complete')
            and 4 <= standard['node_count'] < native['node_count'] <= standard['node_count']+2
            and all(row['edge_count'] == row['node_count']-1 for row in (standard, native))):
        return False
    baseline, candidate = [
        json.loads((trial_dir / row['mode'] / 'result.json').read_text(encoding='utf-8'))
        for row in (standard, native)]
    if (baseline.get('photo_preprocessing') or {}).get('page_rectified'):
        return False
    if not any(node['shape'] == 'unknown' for node in baseline['nodes']):
        return False
    if any(node['shape'] == 'unknown' for node in candidate['nodes']):
        return False

    def chain(result):
        graph = nx.Graph()
        graph.add_edges_from((edge['from'], edge['to']) for edge in result['edges'])
        if max(dict(graph.degree()).values()) > 2:
            return []
        ends = [node for node, degree in graph.degree() if degree == 1]
        centers = {node['id']: node['center'] for node in result['nodes']}
        return [centers[node] for node in nx.shortest_path(graph, *ends)]

    original = chain(baseline)
    expanded = chain(candidate)
    tolerance = min(read_image(image_path).shape[:2])*.025
    for direction in (expanded, expanded[::-1]):
        remaining = iter(direction)
        if original and all(any(math.dist(center, other) < tolerance for other in remaining)
                            for center in original):
            return True
    return False


def choose_digital_consensus(image_path, trial_dir, comparison):
    """Use a geometric result when independent modes agree on a clean diagram.

    Consensus checks location, type and undirected topology. It says nothing
    about arrow directions; those still need visual review.
    """
    if comparison.get('review_first') or not Path(image_path).is_file():
        return None
    image=read_image(image_path)
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    saturation=cv2.cvtColor(image,cv2.COLOR_BGR2HSV)[:,:,1]
    if np.mean(gray>=245)<.9 or np.mean(saturation<20)<.98:
        return None
    rows={item['mode']:item for item in comparison['results']}
    names=('standard','open_strokes','adaptive_close')
    if any(name not in rows or rows[name]['status']!='ok' or
           rows[name]['ruled_paper'] for name in names):
        return None
    graphs=[]
    for name in names:
        path=trial_dir/name/'result.json'
        if not path.is_file():
            return None
        graphs.append(json.loads(path.read_text(encoding='utf-8')))
    baseline=graphs[0]
    nodes=baseline['nodes']
    if (not 5<=len(nodes)<=20 or len(baseline['edges'])<len(nodes)-1 or
            sum(node['shape']=='diamond' for node in nodes)<1):
        return None
    tolerance = min(image.shape[:2])*.025
    if not all(same_graph_geometry(baseline, other, tolerance) for other in graphs[1:]):
        return None
    enlarged = rows.get('digital_upscaled', {})
    if (enlarged.get('status') == 'ok' and enlarged['flow_complete']
            and enlarged['visual_directions'] > rows['standard']['visual_directions']):
        result = json.loads((trial_dir/'digital_upscaled'/'result.json').read_text(encoding='utf-8'))
        if same_graph_geometry(baseline, result, tolerance):
            return {'mode':'digital_upscaled',
                    'reason':'Kết quả phóng to giữ đúng các cặp nối mà các bộ dò đồng thuận và tìm thấy nhiều đầu mũi tên hơn.'}
    return {'mode':'standard',
            'reason':'Ba chế độ hình học đồng ý về vị trí, loại ký hiệu và cặp nút nối trên ảnh sơ đồ số nền trắng; hướng cung vẫn cần kiểm tra.'}


def _has_dark_upper_elbow(gray, source, target):
    """Check a decision's upward, right-angle branch in the original ink."""
    if source['shape'] != 'diamond' or target['shape'] != 'rectangle':
        return False
    sx, sy, sw, _ = source['bbox']
    tx, ty, tw, th = target['bbox']
    source_x = sx + sw // 2
    target_y = ty + th // 2
    if sy - target_y < gray.shape[0] * .05 or abs(tx - source_x) < gray.shape[1] * .1:
        return False
    end_x = tx if tx > source_x else tx + tw
    ink = gray < 160
    radius = max(5, round(min(gray.shape) * .004))
    for x in range(source_x - 2 * radius, source_x + 2 * radius + 1, radius):
        if x - radius < 0 or x + radius >= gray.shape[1]:
            continue
        for y in range(target_y - 3 * radius, target_y + 3 * radius + 1, radius):
            if y - radius < 0 or y + radius >= sy:
                continue
            vertical = ink[y:sy, x-radius:x+radius+1].any(axis=1).mean()
            left, right = sorted((x, end_x))
            horizontal = ink[y-radius:y+radius+1, left:right].any(axis=0).mean()
            if vertical >= .8 and horizontal >= .85:
                return True
    return False


def inspect_long_model_edges(image_path, symbol_graph):
    """Flag distant model arcs unsupported by a ruled-paper ink trace."""
    from photo import suppress_ruled_lines
    from open_strokes import trace_open_stroke_edges
    image_path=Path(image_path)
    nodes=symbol_graph['nodes']
    if not image_path.is_file() or len(nodes)<3 or len(nodes)>20 or any(
            'bbox' not in node or 'center' not in node for node in nodes):
        return {'status':'not_checked','reason':'Không có ảnh hoặc hộp ký hiệu để truy nét.'}
    image=read_image(image_path)
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    cleaned,removed=suppress_ruled_lines(gray)
    if not removed:
        return {'status':'not_checked','reason':'Không có bước khử dòng kẻ phù hợp.'}
    ink=cv2.adaptiveThreshold(cleaned,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                              cv2.THRESH_BINARY_INV,31,12)
    # On ruled paper an adaptive threshold can promote a faint notebook line
    # into a full connector. Requiring support in a darker ink mask catches
    # these false long horizontal links without editing the graph itself.
    dark_ink=np.where(cleaned<160,255,0).astype(np.uint8)
    candidate=nx.complete_graph([node['id'] for node in nodes])
    traced=trace_open_stroke_edges(nodes,ink,candidate)
    dark_traced=trace_open_stroke_edges(nodes,dark_ink,candidate)
    by_id={node['id']:node for node in nodes}
    threshold=min(image.shape[:2])*.35
    suspects=[]
    for edge in symbol_graph['edges']:
        a,b=edge['from'],edge['to']
        if a==b and not edge.get('route'):
            suspects.append({'from':a,'to':b,'center_distance':0,
                             'adaptive_trace':False,'dark_ink_trace':False,
                             'reason':'Cung tự vòng do mô hình đề xuất nhưng không có tuyến dây để xác nhận.'})
            continue
        distance=math.dist(by_id[a]['center'],by_id[b]['center'])
        first,second=by_id[a],by_id[b]
        fx,fy,fw,fh=first['bbox']; sx,sy,sw,sh=second['bbox']
        overlap=max(0,min(fx+fw,sx+sw)-max(fx,sx))
        vertical_gap=max(sy-(fy+fh),fy-(sy+sh),0)
        aligned_rectangles=(first['shape']==second['shape']=='rectangle' and
                            overlap>=.35*min(fw,sw) and
                            vertical_gap>=min(image.shape[:2])*.025)
        if ((distance>=threshold or aligned_rectangles) and
                not dark_traced.has_edge(a,b) and
                not _has_dark_upper_elbow(gray, first, second)):
            suspects.append({'from':a,'to':b,'center_distance':round(distance),
                             'adaptive_trace':traced.has_edge(a,b),
                             'dark_ink_trace':False,
                             'reason':('Hai hộp thẳng hàng có khoảng trống nhưng không thấy nét đậm nối.'
                                       if aligned_rectangles and distance<threshold else
                                       'Cung dài không có nét đậm nối trực tiếp; nét từ dòng kẻ vở có thể gây nhầm.')})
    removed={(item['from'],item['to']) for item in suspects}
    existing={(item['from'],item['to']) for item in symbol_graph['edges']}-removed
    additions=[]
    # Only propose one missing downstream exit from each decision. Other
    # traced pairs (notably two action boxes on the same notebook ruling) are
    # too easy to mistake for a real arc.
    for source in nodes:
        if source['shape']!='diamond' or sum(a==source['id'] for a,b in existing)!=1:
            continue
        options=[]
        for target in nodes:
            if (target['shape']!='rectangle' or
                    target['center'][1] <= source['center'][1] or
                    (source['id'],target['id']) in existing or
                    not dark_traced.has_edge(source['id'],target['id'])):
                continue
            options.append(target)
        if len(options)==1:
            target=options[0]
            additions.append({'from':source['id'],'to':target['id'],
                              'evidence':'Nét đậm nối hai khung và nút quyết định còn thiếu một nhánh ra.'})
    return {'status':'suspect_edges' if suspects else 'no_long_conflicts',
            'ruled_lines_removed':True,'suspect_edges':suspects,
            'proposed_additions':additions,
            'note':'Dùng để ưu tiên kiểm tra; không tự động xóa cung vì nét mực mảnh hoặc điểm hợp nhánh có thể gây thiếu bằng chứng.'}


def build_edge_proposal(symbol_graph, edge_evidence):
    """Build a separate, explicitly provisional graph from image evidence."""
    if edge_evidence.get('status')=='not_checked':
        return None
    removed={(edge['from'],edge['to']) for edge in edge_evidence['suspect_edges']}
    current={(edge['from'],edge['to']) for edge in symbol_graph['edges']}
    added={(edge['from'],edge['to']) for edge in edge_evidence['proposed_additions']}
    proposal=dict(symbol_graph)
    proposal['edges']=[dict(edge) for edge in symbol_graph['edges']
                       if (edge['from'],edge['to']) not in removed]
    proposal['edges'] += [{'from':a,'to':b,'label':'',
                           'detection':'dark_ink_decision_branch'}
                          for a,b in sorted(added-current)]
    proposal['edge_count']=len(proposal['edges'])
    proposal['edge_proposal']={
        'status':'automatic_proposal_needs_review',
        'removed':[list(pair) for pair in sorted(removed)],
        'added':[list(pair) for pair in sorted(added-current)],
        'note':'Đề xuất tự động từ nét đậm và cấu trúc nhánh; cần đối chiếu mũi tên và điểm hợp nhánh trên ảnh.'}
    return proposal


def choose_review_candidate(comparison, model_result=None):
    """Return a candidate and limits; never turn structural checks into accuracy."""
    cv_mode = comparison.get('review_first')
    if cv_mode:
        row = next(item for item in comparison['results'] if item['mode'] == cv_mode)
        return {'backend':'geometric','mode':cv_mode,
                'status':'candidate_review',
                'node_count':row['node_count'],'edge_count':row['edge_count'],
                'return_wire_count':row.get('return_wire_count',0),
                'reason':comparison['selection_reason'],
                'note':'Ưu tiên theo cấu trúc đồ thị; phải xem ảnh đánh dấu trước khi dùng.'}
    if model_result is None:
        return {'backend':None,'mode':None,'status':'needs_manual_review',
                'node_count':None,'edge_count':None,
                'reason':'Không có chế độ hình học nổi bật; mô hình chưa chạy.',
                'note':'Cần xem từng ảnh đánh dấu hoặc chạy lại khi có mô hình cục bộ.'}
    symbols = model_result['symbol_graph']
    check = inspect_model_flow(symbols)
    unknown_count = sum(node['shape'] == 'unknown' for node in symbols['nodes'])
    insufficient_shapes = (symbols['node_count'] == 0 or
                           unknown_count * 2 >= symbols['node_count'])
    flow_issues = check['status'] == 'issues'
    status = 'needs_manual_review' if insufficient_shapes or flow_issues else 'candidate_review'
    return {'backend':'local_model','mode':'tadpole_boxes',
            'status':status,
            'node_count':symbols['node_count'],'edge_count':symbols['edge_count'],
            'flow_structure':check,
            'unknown_shape_count':unknown_count,
            'reason':'Không có chế độ hình học nổi bật; dùng giả thuyết của mô hình cục bộ.',
            'note':('Phần lớn loại ký hiệu chưa xác định; phải kiểm tra lại hộp và cung trên ảnh trước khi dùng.'
                    if insufficient_shapes else
                    'Đồ thị mô hình vi phạm quy tắc lưu đồ cơ bản; cần kiểm tra các nhánh và dây vòng trên ảnh.'
                    if flow_issues else
                    'Mô hình có thể tạo ký hiệu hoặc chữ sai; kiểm tra hộp, cung và điểm nối bị gộp trên ảnh.')}


def usable_blue_graph(symbol_graph):
    """Require a complete, simple flowchart before preferring colored ink."""
    nodes=symbol_graph['nodes']
    shapes=[node['shape'] for node in nodes]
    return (len(nodes)>=5 and symbol_graph['edge_count']>=len(nodes)-1
            and shapes.count('oval')>=2 and shapes.count('diamond')>=1
            and shapes.count('rectangle')>=2
            and all(node['confidence']>=.5 for node in nodes)
            and inspect_model_flow(symbol_graph)['status']=='passes_simple_rules')


def recognize_auto(image_path, output_dir=None, *, use_model=True, labels=None):
    image_path = Path(image_path)
    if labels is not None:
        labels = Path(labels)
        from evaluate import validate_dataset
        dataset = json.loads(labels.read_text(encoding='utf-8'))
        validate_dataset(dataset)
        if not any(sample['image'] == image_path.name for sample in dataset['samples']):
            raise ValueError('Ảnh không có trong file nhãn.')
    output_dir = (Path(output_dir) if output_dir is not None else
                  Path('results/auto_results')/f'{image_path.stem}_{uuid.uuid4().hex[:8]}')
    output_dir.mkdir(parents=True,exist_ok=False)
    trial_dir, comparison = compare_image(image_path,output_dir/'trials')
    consensus=choose_digital_consensus(image_path,trial_dir,comparison)
    if consensus is not None:
        comparison['review_first']=consensus['mode']
        comparison['selection_reason']=consensus['reason']
        comparison['digital_consensus']=consensus['mode']=='standard'
    if comparison.get('review_first') is None:
        rows={row['mode']:row for row in comparison['results']}
        enlarged=rows.get('digital_upscaled')
        native=rows.get('digital_adaptive')
        if (enlarged and native and enlarged['status']=='ok' and native['status']=='ok'
                and enlarged['connected'] and enlarged['node_count']>=8
                and enlarged['edge_count']>=enlarged['node_count']-1
                and enlarged['node_count']==native['node_count']
                and enlarged['edge_count']>native['edge_count']):
            comparison['review_first']='digital_upscaled'
            comparison['selection_reason']=(
                'Ảnh số nhỏ: phóng to khi dò giữ đủ ký hiệu và tìm thêm đường nối. '
                'Cần kiểm tra hướng và các điểm hợp nhánh.')
    if comparison.get('review_first') is None:
        if native_recovers_linear_symbols(image_path, trial_dir, comparison):
            comparison['review_first'] = 'native_adaptive'
            comparison['selection_reason'] = (
                'Dò ảnh gốc giữ nguyên thứ tự các khối và tìm thêm ký hiệu trên cùng đường nối.')
        elif agreed_mode := choose_agreeing_geometry(image_path, trial_dir, comparison):
            comparison['review_first'] = agreed_mode
            comparison['selection_reason'] = (
                'Hai bộ dò tìm được cùng ký hiệu và cặp nối. '
                'Đối chiếu hướng mũi tên trên ảnh đánh dấu.')
    if comparison.get('review_first') is None:
        rows = {row['mode']: row for row in comparison['results']}
        original = rows.get('native_open_strokes')
        photo = rows.get('open_strokes')
        if (original and photo and original['status'] == photo['status'] == 'ok'
                and photo['page_rectified'] and not photo['connected']
                and original['connected'] and original['node_count'] >= 8
                and abs(original['node_count']-photo['node_count']) <= 1
                and original['edge_count'] >= photo['edge_count'] + 2):
            comparison['review_first'] = 'native_open_strokes'
            comparison['selection_reason'] = (
                'Dò nét trên ảnh gốc cho đồ thị liên thông khi nắn trang làm mất đường nối. '
                'Cần đối chiếu hướng mũi tên.')
    background_check=check_colored_background(image_path,trial_dir,comparison)
    if background_check['status']=='outside_paper':
        comparison['review_first']=None
        comparison['selection_reason']='Phần lớn ký hiệu hình học nằm trên nền màu ngoài giấy.'
    if use_model and comparison.get('review_first') in ('blue_ink','blue_ink_strong'):
        selected=next(row for row in comparison['results']
                      if row['mode']==comparison['review_first'])
        open_row=next((row for row in comparison['results']
                       if row['mode']=='open_strokes' and row['status']=='ok'),None)
        if (open_row and selected['node_count']<6
                and open_row['node_count']>=8
                and open_row['edge_count']>=.7*(open_row['node_count']-1)):
            comparison['review_first']=None
            comparison['selection_reason']='Ứng viên mực xanh chỉ nhận được một phần nhỏ sơ đồ; cần xem phương án mô hình.'
    blue_result=(recognize_blue_graph(read_image(image_path)) if image_path.exists()
                 else {'nodes':[],'edges':[],'node_count':0,'edge_count':0})
    blue_selected=usable_blue_graph(blue_result)
    model_result = None
    model_error = None
    if (comparison.get('review_first') is None or comparison.get('digital_consensus')) \
            and not blue_selected and use_model:
        try:
            model_result = recognize_model(image_path,output_dir/'model',boxes=True)
        except (ValueError,RuntimeError) as exc:
            model_error = str(exc)
    decision = choose_review_candidate(comparison,model_result)
    if decision['backend']=='geometric' and decision['mode'] in (
            'digital_upscaled', 'digital_straight', 'digital_filled', 'native_open_strokes'):
        selected=next(row for row in comparison['results']
                      if row['mode']==decision['mode'])
        result_path = trial_dir / decision['mode'] / 'result.json'
        flow = json.loads(result_path.read_text(encoding='utf-8'))['summary']['flow_hypothesis']
        all_arrows_visible = (flow['complete'] and
                              flow['visual_edge_count'] == flow['edge_count'] and
                              not flow['conflict_edge_count'])
        if selected['flow_status'] == 'passes_simple_rules' and all_arrows_visible:
            decision['status'] = 'flow_detected'
            decision['note'] = 'Tất cả cung tìm được đều có dấu hiệu đầu mũi tên. Lưu đồ đạt các quy tắc cấu trúc cơ bản.'
        elif selected['flow_status'] != 'passes_simple_rules':
            decision['status'] = 'needs_manual_review'
            decision['flow_issues'] = flow['issues']
            if flow['status'] == 'issues' and all_arrows_visible:
                decision['status'] = 'structure_warning'
                decision['note'] = ('Các cung nhận dạng có dấu hiệu đầu mũi tên. '
                                    'Xem cảnh báo quy tắc lưu đồ trong báo cáo.')
            elif flow['inferred_edge_count']:
                if decision['mode'] == 'digital_filled':
                    decision['note'] = ('Các cung qua dây dùng chung được suy từ điểm nhập nhánh. '
                                        'Xem đường nối thực tế trên ảnh đánh dấu.')
                else:
                    decision['note'] = ('Một số hướng đi được suy từ bố cục. '
                                        'Xem ảnh đánh dấu và cảnh báo cấu trúc trong báo cáo.')
            else:
                decision['note'] = ' '.join(flow['issues'])
    if blue_selected and comparison.get('review_first') is None:
        decision={'backend':'blue_ink_geometry','mode':'blue_ink_graph',
                  'status':'candidate_review','node_count':blue_result['node_count'],
                  'edge_count':blue_result['edge_count'],
                  'reason':'Ký hiệu mực xanh và các nét nối tạo đồ thị lưu đồ hợp lệ.',
                  'note':'Viền và dây được dò từ ảnh; hướng cung suy theo vị trí trên xuống. '
                         'Cần kiểm tra mũi tên và các nét đứt trên ảnh đánh dấu.'}
        from image_io import write_image
        (output_dir/'blue_ink_graph.json').write_text(
            json.dumps(blue_result,ensure_ascii=False,indent=2),encoding='utf-8')
        write_image(output_dir/'blue_ink_graph.png',
                    draw_symbol_preview(read_image(image_path),blue_result,
                                        'Blue ink geometry; directions inferred top to bottom.'))
    decision['background_check']=background_check
    if decision['backend'] == 'local_model':
        alignment = check_visual_alignment(comparison,trial_dir,
                                           model_result['symbol_graph'],image_path)
        decision['visual_alignment'] = alignment
        if alignment.get('reference_mode')=='blue_ink_rectangles':
            preview=read_image(image_path).copy()
            for proposal in alignment['reference_boxes']:
                x,y,w,h=proposal['bbox']
                cv2.rectangle(preview,(x,y),(x+w,y+h),(40,180,40),3)
            from image_io import write_image
            write_image(output_dir/'blue_ink_rectangles.png',preview)
            decision['blue_ink_rectangles_preview']='blue_ink_rectangles.png'
        if alignment['status'] == 'mismatch':
            decision.update(
                backend=None, mode=None, node_count=None, edge_count=None,
                status='needs_manual_review',
                reason=alignment['reason'],
                note=('Khung mô hình lệch khỏi các ký hiệu dò được từ ảnh. '
                      'Chưa chọn đồ thị để sử dụng.'),
            )
            decision['rejected_model_preview'] = 'model/symbol_preview.png'
            reference = trial_dir / alignment['reference_mode'] / 'detected.png'
            if reference.is_file():
                decision['preview'] = str(reference.relative_to(output_dir))
            elif decision.get('blue_ink_rectangles_preview'):
                decision['preview'] = decision['blue_ink_rectangles_preview']
    if decision['backend'] == 'local_model':
        edge_evidence=inspect_long_model_edges(image_path,model_result['symbol_graph'])
        decision['edge_evidence']=edge_evidence
        proposed=build_edge_proposal(model_result['symbol_graph'],edge_evidence)
        if proposed is not None and (proposed['edge_proposal']['removed'] or
                                     proposed['edge_proposal']['added']):
            (output_dir/'model'/'edge_proposal.json').write_text(
                json.dumps(proposed,ensure_ascii=False,indent=2),encoding='utf-8')
            decision['edge_proposal']='model/edge_proposal.json'
        if edge_evidence['status']=='suspect_edges':
            decision['status']='needs_manual_review'
            decision['note']='Có cung dài chưa được nét mực xác nhận; xem edge_evidence trong decision.json.'
    decision['image'] = str(image_path.resolve())
    decision['comparison'] = str((trial_dir/'comparison.json').relative_to(output_dir))
    decision['model_error'] = model_error
    if decision['backend'] == 'geometric':
        folder = trial_dir/decision['mode']
        decision['result'] = str((folder/'result.json').relative_to(output_dir))
        decision['preview'] = str((folder/'directed_connections.png').relative_to(output_dir))
    elif decision['backend'] == 'local_model':
        decision['result'] = 'model/result.json'
        decision['preview'] = 'model/symbol_preview.png'
        decision['symbol_graph'] = 'model/symbol_graph.json'
        decision['collapsed_junctions'] = model_result['symbol_graph']['collapsed_junctions']
        decision['return_corrections'] = model_result['symbol_graph'].get('return_corrections',[])
        decision['terminal_corrections'] = model_result['symbol_graph'].get('terminal_corrections',[])
        decision['oval_corrections'] = model_result['symbol_graph'].get('oval_corrections',[])
        decision['visible_elbow_corrections'] = model_result['symbol_graph'].get('visible_elbow_corrections',[])
        decision['start_corrections'] = model_result['symbol_graph'].get('start_corrections',[])
        decision['unsupported_initials'] = model_result['symbol_graph'].get('unsupported_initials',[])
        decision['warnings'] = model_result['symbol_graph']['warnings']
        if decision.get('edge_proposal'):
            from image_io import write_image
            write_image(output_dir/'model'/'edge_proposal.png',draw_symbol_preview(
                read_image(image_path),proposed,
                'Automatic arc proposal; review arrows and junctions.'))
            decision['base_model_graph']='model/symbol_graph.json'
            decision['result']=decision['edge_proposal']
            decision['symbol_graph']=decision['edge_proposal']
            decision['preview']='model/edge_proposal.png'
            decision['edge_count']=proposed['edge_count']
            decision['status']='needs_manual_review'
            decision['note']='Đang hiển thị đồ thị cung đề xuất tự động; kiểm tra mũi tên và điểm hợp nhánh trên ảnh.'
    elif decision['backend'] == 'blue_ink_geometry':
        decision['result'] = 'blue_ink_graph.json'
        decision['preview'] = 'blue_ink_graph.png'
        decision['warnings'] = blue_result['warnings']
    if decision['backend']=='geometric' and comparison.get('digital_consensus') \
            and model_result is not None:
        from graph_fusion import fuse_model_directions
        from image_io import write_image
        geometric=json.loads((output_dir/decision['result']).read_text(encoding='utf-8'))
        directed_proposal=fuse_model_directions(geometric,model_result)
        if directed_proposal is not None:
            (output_dir/'directed_proposal.json').write_text(
                json.dumps(directed_proposal,ensure_ascii=False,indent=2),encoding='utf-8')
            write_image(output_dir/'directed_proposal.png',draw_symbol_preview(
                read_image(image_path),directed_proposal,
                'Model directions on geometric boxes; review arrows.'))
            decision['directed_proposal']='directed_proposal.json'
            decision['directed_proposal_preview']='directed_proposal.png'
            decision['direction_status']='automatic_proposal_needs_review'
            if labels is not None:
                flow_evaluation=evaluate_symbol_graph(directed_proposal,labels,image_path)
                (output_dir/'directed_proposal_evaluation.json').write_text(
                    json.dumps(flow_evaluation,ensure_ascii=False,indent=2),encoding='utf-8')
                decision['directed_proposal_evaluation']='directed_proposal_evaluation.json'
                decision['directed_proposal_evaluation_summary']=flow_evaluation
    if labels is not None and decision['backend'] is not None:
        if decision['backend'] == 'geometric':
            if decision['mode'] in ('digital_upscaled', 'digital_straight', 'digital_filled'):
                geometric=json.loads((output_dir/decision['result']).read_text(encoding='utf-8'))
                flow_edges = [{'from': edge['flow_from'], 'to': edge['flow_to']}
                              for edge in geometric['edges'] if 'flow_from' in edge]
                flow_edges.extend(geometric['return_wires'])
                evaluation=evaluate_symbol_graph(geometric,labels,image_path,flow_edges=flow_edges)
                (output_dir/'evaluation.json').write_text(
                    json.dumps(evaluation,ensure_ascii=False,indent=2),encoding='utf-8')
                decision['evaluation']='evaluation.json'
                decision['evaluation_summary']=evaluation
            else:
                from evaluate import evaluate
                options=dict(MODES[decision['mode']])
                use_photo=options.pop('photo',True)
                report = evaluate(labels,output_dir/'evaluation',uml=True,photo=use_photo,
                                  infer_topology=True,only_images=[image_path.name],
                                  **options)
                decision['evaluation'] = 'evaluation/report.json'
                decision['evaluation_summary'] = report['summary']
        else:
            symbol_graph=(blue_result if decision['backend']=='blue_ink_geometry'
                          else proposed if decision.get('edge_proposal')
                          else model_result['symbol_graph'])
            evaluation = evaluate_symbol_graph(symbol_graph,labels,image_path)
            (output_dir/'evaluation.json').write_text(
                json.dumps(evaluation,ensure_ascii=False,indent=2),encoding='utf-8')
            decision['evaluation'] = 'evaluation.json'
            decision['evaluation_summary'] = evaluation
    if decision.get('directed_proposal'):
        decision['base_geometry_result']=decision['result']
        decision['base_geometry_preview']=decision['preview']
        if decision.get('evaluation'):
            decision['base_geometry_evaluation']=decision['evaluation']
        decision['result']=decision['directed_proposal']
        decision['preview']=decision['directed_proposal_preview']
        if decision.get('directed_proposal_evaluation'):
            decision['evaluation']=decision['directed_proposal_evaluation']
            decision['evaluation_summary']=decision['directed_proposal_evaluation_summary']
        decision['status']='needs_manual_review'
        decision['note']='Khung từ ba chế độ hình học đồng thuận; hướng cung do mô hình gợi ý qua ghép đồ thị duy nhất. Kiểm tra mũi tên trên ảnh.'
    (output_dir/'decision.json').write_text(
        json.dumps(decision,ensure_ascii=False,indent=2),encoding='utf-8')
    preview = (f'<img src="{escape(decision["preview"])}" alt="Kết quả cần kiểm tra">'
               if decision.get('preview') else '')
    result_link = (f'<a href="{escape(decision["result"])}">JSON kết quả</a> · '
                   if decision.get('result') else '')
    evaluation_link = (f'<a href="{escape(decision["evaluation"])}">Đánh giá theo nhãn</a> · '
                       if decision.get('evaluation') else '')
    rejected_link = ''
    if decision.get('rejected_model_preview') and (output_dir / decision['rejected_model_preview']).is_file():
        rejected_link = (f'<a href="{escape(decision["rejected_model_preview"])}">'
                         'Xem ảnh mô hình bị loại</a> · ')
    directed_section = (
        f'<section><h2>Đề xuất hướng cung từ ghép đồ thị</h2>'
        f'<p>Hướng do mô hình gợi ý; kiểm tra mũi tên trên ảnh.</p>'
        f'<p><a href="{escape(decision["base_geometry_result"])}">Đồ thị hình học ban đầu</a>'
        + (f' · <a href="{escape(decision["base_geometry_evaluation"])}">Đánh giá hướng hình học</a>'
           if decision.get('base_geometry_evaluation') else '')
        + '</p>'
        f'</section>' if decision.get('directed_proposal') else '')
    flow_section = ''
    if decision.get('flow_issues'):
        items = ''.join(f'<li>{escape(issue)}</li>' for issue in decision['flow_issues'])
        flow_section = f'<section><h2>Kiểm tra cấu trúc lưu đồ</h2><ul>{items}</ul></section>'
    status_label = AUTO_STATUS_LABELS.get(decision['status'], decision['status'])
    html = ('<!doctype html><html lang="vi"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Thử ảnh sơ đồ</title><style>body{font:16px system-ui,sans-serif;'
            'max-width:1000px;margin:auto;padding:24px}img{max-width:100%;max-height:950px}'
            'a{color:#185ca6}</style></head><body><h1>Giả thuyết nhận dạng</h1>'
            f'<p><strong>{escape(decision["backend"] or "Chưa chọn")}</strong> '
            f'({escape(status_label)}): '
            f'{escape(decision["reason"])}</p><p>{escape(decision["note"])}</p>'
            f'<p>{result_link}{evaluation_link}{rejected_link}<a href="{escape(str((trial_dir/"index.html").relative_to(output_dir)))}">'
            'So sánh các chế độ hình học</a> · <a href="decision.json">Quyết định JSON</a></p>'
            f'{preview}{flow_section}{directed_section}</body></html>')
    (output_dir/'index.html').write_text(html,encoding='utf-8')
    return output_dir,decision


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Thử nhận sơ đồ ảnh mới, chọn ứng viên để kiểm tra.')
    parser.add_argument('image',type=Path)
    parser.add_argument('--output',type=Path,help='Thư mục kết quả mới; mặc định tạo tên riêng.')
    parser.add_argument('--no-model',action='store_true',help='Chỉ chạy các chế độ hình học.')
    parser.add_argument('--labels',type=Path,help='File nhãn đã kiểm tra để chấm phương án được chọn.')
    args = parser.parse_args()
    folder,decision = recognize_auto(args.image,args.output,use_model=not args.no_model,
                                     labels=args.labels)
    print(f"{decision['backend'] or 'Chưa chọn'} [{decision['status']}]: "
          f"{decision['node_count']} nút, {decision['edge_count']} cung/cạnh. "
          f"Xem {folder/'index.html'}")
