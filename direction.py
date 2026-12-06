"""Nhận đầu mũi tên dạng chữ V ở ngoài viền ký hiệu."""
import cv2
import numpy as np


def infer_routed_flow(nodes, graph, edges):
    """Infer a flow hypothesis for a routed hand-drawn flowchart.

    Visual arrowheads take precedence. Every other assignment remains marked
    as graph topology inference, not as a detected arrowhead.
    """
    by_id = {node['id']: node for node in nodes}
    if not nodes:
        return
    top_id = min(nodes, key=lambda node: node['center'][1])['id']
    for edge in edges:
        a, b = edge['from'], edge['to']
        if edge['direction'] == 'arrowhead':
            edge['flow_from'], edge['flow_to'] = a, b
            edge['flow_basis'] = 'arrowhead'
            continue
        detection = (graph.get_edge_data(a, b) or {}).get('detection')
        if detection == 'outer_left_return':
            source, target = sorted((a, b), key=lambda n: by_id[n]['center'][1])
        elif detection in ('inner_left_junction_return',
                           'outer_right_return', 'outer_right_branch'):
            target, source = sorted((a, b), key=lambda n: by_id[n]['center'][1])
        elif (by_id[a]['shape'] == 'oval' and graph.degree(a) == 1 and a != top_id):
            source, target = b, a
        elif (by_id[b]['shape'] == 'oval' and graph.degree(b) == 1 and b != top_id):
            source, target = a, b
        else:
            source, target = sorted((a, b), key=lambda n: by_id[n]['center'][1])
            if by_id[source]['center'][1] == by_id[target]['center'][1]:
                continue
        edge['flow_from'], edge['flow_to'] = int(source), int(target)
        edge['flow_basis'] = 'graph_topology'
        edge['inferred_from'], edge['inferred_to'] = int(source), int(target)
        edge['direction_basis'] = 'graph_topology'


def _tip_near_node(tip, node, axis, sign, reach):
    x, y, w, h = node['bbox']
    tx, ty = tip
    allowance = 3 if node['shape'] != 'diamond' else -4
    if axis == 1:  # Chiều dọc.
        face = y if sign > 0 else y + h
        distance = (face - ty) * sign
        return -allowance <= distance <= reach and x-6 <= tx <= x+w+6
    face = x if sign > 0 else x + w
    distance = (face - tx) * sign
    return -allowance <= distance <= reach and y-6 <= ty <= y+h+6


def _find_head(binary, target, source, scale, axis_override=None):
    sx, sy = source['center']
    tx, ty = target['center']
    axis = int(abs(ty-sy) >= abs(tx-sx)) if axis_override is None else axis_override
    if (ty-sy if axis == 1 else tx-sx) == 0:
        return None
    sign = 1 if (ty-sy if axis == 1 else tx-sx) > 0 else -1
    reach = max(25, round(scale * 0.07))
    if target['shape'] in ('oval', 'diamond'):
        reach = min(reach, max(25, round(scale * 0.05)))
    x, y, w, h = target['bbox']
    # Vùng dò mỗi đầu chỉ chiếm phần gần ký hiệu đó: tránh nhận cánh của
    # mũi tên bên kia thành một đầu mũi tên quay ngược trên đoạn nối ngắn.
    source_box = source['bbox']
    target_face = (y if sign > 0 else y+h) if axis == 1 else (x if sign > 0 else x+w)
    source_face = source_box[axis] + (source_box[axis+2] if sign > 0 else 0)
    gap = (target_face-source_face)*sign
    if gap > 0:
        reach = min(reach, max(5, int(gap*.45)))
    corridor = max(25, round(scale * 0.06))
    if target['shape'] == 'diamond':
        # Hai cạnh xiên của hình thoi dễ tạo V giả ở xa trục dây nối.
        corridor = min(corridor, max(10, round(scale * 0.025)))
    if axis == 1:
        xa, xb = max(0, tx-corridor), min(binary.shape[1],tx+corridor+1)
        face = y if sign > 0 else y+h
        ya, yb = max(0,face-reach-5), min(binary.shape[0],face+reach+6)
    else:
        ya, yb = max(0, ty-corridor), min(binary.shape[0],ty+corridor+1)
        face = x if sign > 0 else x+w
        xa, xb = max(0,face-reach-5), min(binary.shape[1],face+reach+6)
    region = binary[ya:yb,xa:xb]
    if not region.size:
        return None
    yy, xx = np.where(region > 0)
    # Lấy mẫu thưa ở vùng mực; V thật có cả hai cánh cùng quay về phía nguồn.
    pixels = [(int(px+xa),int(py+ya)) for px,py in zip(xx[::2],yy[::2])]
    ink = cv2.dilate(binary, np.ones((3,3),np.uint8))
    small = scale < 900
    lengths = [max(9 if small else 18,round(scale*f)) for f in (0.016,0.024,0.033,0.045)]
    if target['shape'] == 'diamond':
        lengths = [max(6 if small else 9,round(scale*0.012)), *lengths]
    minimum_lateral = (4 if small else 6) if target['shape'] == 'diamond' else (5 if small else 10)
    fractions = (0.25,0.375,0.5,0.625,0.75,0.875,1.0)
    for tip in pixels:
        if not _tip_near_node(tip,target,axis,sign,reach):
            continue
        for length in lengths:
            for ratio in (0.65,0.85,1.1):
                if length*ratio < minimum_lateral:
                    continue
                support=[]
                for side in (-1,1):
                    hits=0
                    for fraction in fractions:
                        advance=round(-sign*length*fraction)
                        lateral=round(side*ratio*length*fraction)
                        px=tip[0]+(lateral if axis==1 else advance)
                        py=tip[1]+(advance if axis==1 else lateral)
                        if 0<=px<binary.shape[1] and 0<=py<binary.shape[0] and ink[py,px]:
                            hits+=1
                    support.append(hits)
                if min(support)>=(5 if small else 6):
                    return tip
    return None


def _rotate_node_ccw(node, original_width):
    x, y, width, height = node['bbox']
    cx, cy = node['center']
    return {'shape': node['shape'],
            'center': [cy, original_width - 1 - cx],
            'bbox': [y, original_width - x - width, height, width]}


def _filled_head_at_rectangle(binary, target, source, scale):
    """Find a compact ink flare just before a box, wider than its wire shaft.

    Called only to resolve a competing V-shaped hit at a diamond vertex on a
    small sketch. The caller has already rotated horizontal wires to vertical.
    """
    if target['shape'] != 'rectangle':
        return False
    x, y, w, h = target['bbox']
    sign = 1 if target['center'][1] > source['center'][1] else -1
    face = y if sign > 0 else y+h
    source_box = source['bbox']
    source_face = source_box[1]+source_box[3] if sign > 0 else source_box[1]
    if (face-source_face)*sign < 15:
        return False
    half_width = max(10, round(scale*.024))
    center_x = target['center'][0]
    left, right = max(0, center_x-half_width), min(binary.shape[1], center_x+half_width+1)
    if right-left < 15:
        return False
    widths = []
    for offset in range(2, 28):
        row = face-sign*offset
        widths.append(int(np.count_nonzero(binary[row, left:right]))
                      if 0 <= row < binary.shape[0] else 0)
    flare = max(widths[:8])
    shaft = float(np.median(widths[13:23]))
    return shaft >= 3 and flare >= 10 and flare >= 2.5*shaft


def _deskew_nodes(nodes, binary):
    """Ước lượng góc nghiêng chung từ đoạn thẳng dài, rồi dò lại hộp ký hiệu."""
    from recognition import detect_nodes

    scale = min(binary.shape)
    lines = cv2.HoughLinesP(binary, 1, np.pi/1800, threshold=50,
                            minLineLength=max(30, int(scale*.08)), maxLineGap=5)
    if lines is None:
        return None
    estimates = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        angle = (np.degrees(np.arctan2(y2-y1, x2-x1))+45) % 90-45
        if abs(angle) <= 15:
            estimates.append((angle, np.hypot(x2-x1, y2-y1)))
    if not estimates:
        return None
    estimates.sort()
    cumulative = np.cumsum([length for _, length in estimates])
    angle = estimates[int(np.searchsorted(cumulative, cumulative[-1]/2))][0]
    agreement = sum(length for value, length in estimates if abs(value-angle) <= 2)/cumulative[-1]
    if abs(angle) < .5 or agreement < .7:
        return None
    height, width = binary.shape
    matrix = cv2.getRotationMatrix2D((width/2, height/2), float(angle), 1)
    # Đệm để không cắt các ký hiệu sát mép khi xoay.
    pad = int(np.ceil(max(width, height)*.3))
    matrix[:, 2] += pad
    aligned = cv2.warpAffine(binary, matrix, (width+2*pad, height+2*pad),
                             flags=cv2.INTER_NEAREST, borderValue=0)
    detected = detect_nodes(aligned)
    remapped, used = [], set()
    for node in nodes:
        center = matrix @ np.array([*node['center'], 1])
        candidates = [(np.linalg.norm(np.array(other['center'])-center), i)
                      for i, other in enumerate(detected) if i not in used]
        if not candidates:
            return None
        distance, index = min(candidates)
        if distance > max(5, scale*.02):
            return None
        used.add(index)
        remapped.append(dict(detected[index], id=node['id']))
    return aligned, remapped


def orient_edges(nodes, graph, binary, _allow_deskew=True, _scale=None):
    """Trả về hướng có bằng chứng đầu mũi tên; cạnh còn lại giữ vô hướng."""
    scale = min(binary.shape) if _scale is None else _scale
    by_id = {node['id']: node for node in nodes}
    result = []
    ambiguous_pairs = set()
    rotated = None
    rotated_nodes = None
    for a, b in graph.edges():
        dx = abs(by_id[a]['center'][0] - by_id[b]['center'][0])
        dy = abs(by_id[a]['center'][1] - by_id[b]['center'][1])
        if dx >= dy:
            if rotated is None:
                rotated = cv2.rotate(binary, cv2.ROTATE_90_COUNTERCLOCKWISE)
                rotated_nodes = {node_id: _rotate_node_ccw(node, binary.shape[1])
                                 for node_id, node in by_id.items()}
            current = rotated
            lookup = rotated_nodes
        else:
            current = binary
            lookup = by_id
        at_a = _find_head(current, lookup[a], lookup[b], scale)
        at_b = _find_head(current, lookup[b], lookup[a], scale)
        if at_a is None and at_b is None and (scale < 900 or any(lookup[i]['shape']=='diamond' for i in (a,b))):
            # Đường gấp khúc có thể đi vào cạnh bên hình thoi dù hai tâm lệch dọc.
            alternate=cv2.rotate(current,cv2.ROTATE_90_COUNTERCLOCKWISE)
            node_a=_rotate_node_ccw(lookup[a],current.shape[1])
            node_b=_rotate_node_ccw(lookup[b],current.shape[1])
            at_a=_find_head(alternate,node_a,node_b,scale,axis_override=1)
            at_b=_find_head(alternate,node_b,node_a,scale,axis_override=1)
        if min(binary.shape) < 900 and {lookup[a]['shape'], lookup[b]['shape']} == {'rectangle', 'diamond'}:
            rectangle = a if lookup[a]['shape'] == 'rectangle' else b
            diamond = b if rectangle == a else a
            diamond_hit = at_b if diamond == b else at_a
            if diamond_hit is not None and _filled_head_at_rectangle(
                    current, lookup[rectangle], lookup[diamond], scale):
                result.append({'from': int(diamond), 'to': int(rectangle),
                               'direction': 'arrowhead'})
                continue
        if (at_a is None) != (at_b is None):
            source, target = (b, a) if at_a is not None else (a, b)
            result.append({'from': int(source), 'to': int(target), 'direction': 'arrowhead'})
        else:
            if at_a is not None and at_b is not None:
                ambiguous_pairs.add(frozenset((a,b)))
            result.append({'from': int(a), 'to': int(b), 'direction': 'unknown'})
    if _allow_deskew and any(edge['direction']=='unknown' for edge in result):
        deskewed = _deskew_nodes(nodes, binary)
        if deskewed is not None:
            aligned, remapped = deskewed
            fallback = orient_edges(remapped, graph, aligned, _allow_deskew=False, _scale=scale)
            result = [other if edge['direction']=='unknown' and
                      frozenset((edge['from'],edge['to'])) not in ambiguous_pairs else edge
                      for edge, other in zip(result, fallback)]
    # A head at one port can be claimed by two neighboring edges. If one wire
    # is centered on that port and the other is far off-axis, keep the former.
    for target in graph.nodes:
        incoming = [edge for edge in result
                    if edge['direction'] == 'arrowhead' and edge['to'] == target]
        if len(incoming) < 2:
            continue
        tx, ty = by_id[target]['center']
        _, _, tw, th = by_id[target]['bbox']
        def port_alignment(edge):
            sx, sy = by_id[edge['from']]['center']
            horizontal = abs(sx-tx) >= abs(sy-ty)
            offset = sx-tx if horizontal else sy-ty
            return ((0 if horizontal else 1, 1 if offset > 0 else -1),
                    abs(sy-ty) if horizontal else abs(sx-tx),
                    th if horizontal else tw)
        for edge in incoming:
            side, deviation, span = port_alignment(edge)
            if deviation <= span*.75:
                continue
            aligned = any(other is not edge and
                          port_alignment(other)[0] == side and
                          port_alignment(other)[1] <= span*.25
                          for other in incoming)
            if aligned:
                edge['direction'] = 'unknown'
    return result
