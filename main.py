"""Nhận dạng sơ đồ khối đơn giản và chuyển thành đồ thị."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from time import perf_counter
from datetime import datetime
import uuid

import cv2
import networkx as nx
import numpy as np
from recognition import detect_nodes, detect_uml_nodes, detect_er_nodes, detect_palette_diagram, detect_blue_filled_rectangles, detect_edge_instances, remove_uml_frames, bridge_uml_crossings, build_graph, reclassify_wide_rectangles, refine_handdrawn_uml_shapes, bridge_short_io_to_end, merge_predefined_process_symbols
from graph_analysis import analyze_graph, analyze_directions, check_simple_flowchart, draw_graph, draw_connections, draw_direction_hypotheses
from image_io import read_image, write_image
from report_html import write_report
from direction import orient_edges, infer_routed_flow
from digital_routes import mark_rounded_boxes, trace_digital_routes, trace_straight_arrows
from filled_diagrams import extract_filled_diagram
from open_strokes import detect_open_stroke_nodes, trace_open_stroke_edges, trace_outer_left_returns, trace_outer_right_returns, trace_inner_left_returns, trace_parallel_decision_return, trace_filled_box_left_returns, trace_bottom_bus_returns, align_open_stroke_centers, supplement_open_rectangles, refine_handdrawn_edges, refine_blue_ink_nodes, refine_open_ellipses
from photo import prepare_photo,draw_page_selection,orient_and_crop
from er_graph import prune_basic_er_edges


def preprocess(image: np.ndarray, *, adaptive: bool = False,
               close_gaps: bool = False) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    # Mép ảnh thường là nền. Ảnh nền sáng dùng nét tối; nền tối dùng nét sáng.
    border = np.concatenate((gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]))
    threshold_type = cv2.THRESH_BINARY_INV if np.median(border) >= 128 else cv2.THRESH_BINARY
    if adaptive:
        binary = cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                       threshold_type,51,8)
    else:
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        binary = cv2.threshold(gray, 0, 255, threshold_type + cv2.THRESH_OTSU)[1]
    return (cv2.morphologyEx(binary,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
            if close_gaps else binary)


def default_output_path(input_path: Path) -> Path:
    """Tên riêng cho mỗi lần chạy, kể cả nhiều lần trong cùng một giây."""
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    return Path('results') / f'{input_path.stem}_{stamp}_{uuid.uuid4().hex[:8]}'


def remove_connector_loops(nodes):
    """Bỏ vùng khép kín do đường quay lại đi sát và chồng lên hai ký hiệu."""
    def overlap_ratio(a, b):
        x, y, w, h = a['bbox']
        bx, by, bw, bh = b['bbox']
        overlap = max(0, min(x+w, bx+bw)-max(x, bx)) * max(0, min(y+h, by+bh)-max(y, by))
        return overlap / min(w*h, bw*bh)

    kept = [node for node in nodes if not (
        node['shape'] == 'oval' and
        sum(overlap_ratio(node, other) > .2 for other in nodes if other is not node) >= 2
    )]
    for index, node in enumerate(kept):
        node['id'] = index
    return kept


def orient_tilted_blue_boxes(image, binary, nodes, graph, edges, scale):
    """Retry arrowheads after straightening a gently tilted filled-box chain."""
    ordered=sorted(nodes,key=lambda node:node['center'][1])
    if len(ordered)<3:
        return edges
    dx=ordered[-1]['center'][0]-ordered[0]['center'][0]
    dy=ordered[-1]['center'][1]-ordered[0]['center'][1]
    if dy<=0 or not .08<=abs(dx/dy)<=.24:
        return edges
    angle=-float(np.degrees(np.arctan2(dx,dy)))
    height,width=binary.shape
    pad=round(max(height,width)*.2)
    matrix=cv2.getRotationMatrix2D((width/2,height/2),angle,1)
    matrix[:,2]+=pad
    size=(width+2*pad,height+2*pad)
    aligned=cv2.warpAffine(binary,matrix,size,flags=cv2.INTER_NEAREST,borderValue=0)
    color=cv2.warpAffine(image,matrix,size,borderValue=(255,255,255))
    proposals=detect_blue_filled_rectangles(color)
    if len(proposals)!=len(nodes):
        return edges
    remapped=[]
    for source,proposal in zip(ordered,proposals):
        target=matrix@np.array([*source['center'],1])
        if np.linalg.norm(target-np.asarray(proposal['center']))>min(proposal['bbox'][2:])*.2:
            return edges
        remapped.append(dict(proposal,id=source['id']))
    alternative=orient_edges(remapped,graph,aligned,_allow_deskew=False,_scale=scale)
    if sum(edge['direction']=='arrowhead' for edge in alternative)>sum(
            edge['direction']=='arrowhead' for edge in edges):
        return alternative
    return edges


def unrotate_extraction(result, original_shape, rotation):
    """Map a successful 90-degree retry back onto the supplied image."""
    binary,nodes,graph,edges=result
    height,width=original_shape[:2]
    def point(value):
        x,y=value
        return [y,height-1-x] if rotation==cv2.ROTATE_90_CLOCKWISE else [width-1-y,x]
    def box(value):
        x,y,w,h=value
        return [y,height-x-w,h,w] if rotation==cv2.ROTATE_90_CLOCKWISE else [width-y-h,x,h,w]
    for node in nodes:
        node['bbox']=box(node['bbox'])
        node['center']=point(node['center'])
        graph.nodes[node['id']]['bbox']=node['bbox']
        graph.nodes[node['id']]['center']=node['center']
    for _,_,attrs in graph.edges(data=True):
        if attrs.get('route'):
            attrs['route']=[point(item) for item in attrs['route']]
    for edge in edges:
        if edge.get('route'):
            edge['route']=[point(item) for item in edge['route']]
    for wire in graph.graph.get('return_wires',[]):
        wire['route']=[point(item) for item in wire['route']]
    inverse=(cv2.ROTATE_90_COUNTERCLOCKWISE if rotation==cv2.ROTATE_90_CLOCKWISE
             else cv2.ROTATE_90_CLOCKWISE)
    graph.graph['orientation_retry']='clockwise' if rotation==cv2.ROTATE_90_CLOCKWISE else 'counterclockwise'
    return cv2.rotate(binary,inverse),nodes,graph,edges


def extract_graph(image: np.ndarray, *, uml: bool = False, er: bool = False,
                  graph_mode: bool = False, adaptive: bool = False,
                  close_gaps: bool = False, infer_topology: bool = False,
                  open_strokes: bool = False, hybrid_strokes: bool = False,
                  ruled_photo: bool = False,
                  er_basic_structure: bool = False,
                  blue_ink: bool = False,
                  weak_top_oval=None,
                  node_hints=None,
                  _rotation_retry: bool = True):
    """One extraction path shared by recognition and labeled evaluation."""
    binary = preprocess(image, adaptive=adaptive, close_gaps=close_gaps)
    connector_binary = remove_uml_frames(binary) if uml else binary
    palette_mode = False
    filled_blue_boxes = False
    nodes = (detect_er_nodes(binary) if er else
             detect_uml_nodes(connector_binary, cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)) if uml else detect_nodes(binary))
    if open_strokes:
        nodes = detect_open_stroke_nodes(binary)
        if blue_ink:
            nodes = refine_blue_ink_nodes(nodes, binary)
            if weak_top_oval is not None and nodes:
                first = min(nodes, key=lambda node: node['center'][1])
                x, y, w, h = weak_top_oval['bbox']
                fx, fy, fw, fh = first['bbox']
                if (first['shape'] == 'rectangle' and y+h < fy and
                        fy-(y+h) < 1.2*fh and
                        abs(x+w/2-first['center'][0]) < .35*w and
                        all(node['center'][1] > y+h for node in nodes)):
                    proposal = dict(id=0, shape='oval', bbox=[x,y,w,h],
                                    center=[x+w//2,y+h//2], area=float(w*h),
                                    source='faint_blue_outline',
                                    outline_score=weak_top_oval['outline_score'])
                    nodes = sorted([*nodes, proposal], key=lambda node:(node['center'][1],node['center'][0]))
                    for index, node in enumerate(nodes):
                        node['id'] = index
        else:
            nodes = refine_open_ellipses(nodes, binary)
    if node_hints is not None:
        nodes = []
        for hint in node_hints:
            x, y, w, h = hint['bbox']
            nodes.append(dict(id=hint['id'], shape=hint['shape'],
                              bbox=[x, y, w, h], center=[x+w//2, y+h//2],
                              area=float(w*h), source='manual_hint'))
    if not (uml or er or graph_mode or node_hints is not None):
        nodes = remove_connector_loops(nodes)
    if graph_mode:
        oval_areas=[node['area'] for node in nodes if node['shape']=='oval']
        if len(oval_areas)>=3:
            typical=float(np.median(oval_areas))
            nodes=[node for node in nodes if node['shape']=='oval' and node['area']>=typical*.35]
            for index,node in enumerate(nodes): node['id']=index
    if uml:
        palette = None if open_strokes or node_hints is not None else detect_palette_diagram(image)
        if palette is not None and len(palette[0]) >= 3:
            nodes, connector_binary = palette
            palette_mode = True
        elif not open_strokes and node_hints is None:
            blue_boxes=detect_blue_filled_rectangles(image)
            if blue_boxes:
                nodes=blue_boxes
                filled_blue_boxes = True
        connector_binary = bridge_uml_crossings(connector_binary)
    if uml and close_gaps and not palette_mode and not filled_blue_boxes and not open_strokes and node_hints is None:
        # Closing small gaps helps topology but rounds narrow boxes. Match
        # centers to the unclosed image and reuse its more faithful shapes.
        original_binary=preprocess(image,adaptive=adaptive)
        original_nodes=detect_uml_nodes(remove_uml_frames(original_binary),
                                        cv2.cvtColor(image,cv2.COLOR_BGR2GRAY))
        tolerance=min(binary.shape)*.02
        candidates=sorted(((float(np.hypot(node['center'][0]-other['center'][0],
                                            node['center'][1]-other['center'][1])),node,other)
                           for node in nodes for other in original_nodes
                           if other['shape']!='unknown'),key=lambda item:item[0])
        used_nodes=set()
        used_original=set()
        for distance,node,other in candidates:
            if distance>tolerance:
                break
            if node['id'] in used_nodes or other['id'] in used_original:
                continue
            node['shape']=other['shape']
            used_nodes.add(node['id'])
            used_original.add(other['id'])
    if uml and hybrid_strokes and not palette_mode and node_hints is None:
        nodes = supplement_open_rectangles(binary, nodes)
    if uml and adaptive and close_gaps:
        nodes = reclassify_wide_rectangles(binary, nodes)
    if uml and adaptive and not (palette_mode or filled_blue_boxes or open_strokes or node_hints is not None):
        nodes = refine_handdrawn_uml_shapes(binary, nodes)
    if uml and not (palette_mode or filled_blue_boxes or open_strokes or node_hints is not None):
        nodes = merge_predefined_process_symbols(nodes)
    graph = build_graph(nodes, connector_binary, .0015 if er else .001 if palette_mode else .003 if uml else .012,
                        .025 if er else .08 if open_strokes or node_hints is not None else .03 if uml else .06,
                        .0015 if er else .0002 if palette_mode else .04)
    if uml and adaptive and not (palette_mode or filled_blue_boxes or open_strokes):
        graph = bridge_short_io_to_end(nodes, connector_binary, graph)
    if er_basic_structure:
        if not er:
            raise ValueError('--er-basic-structure chỉ dùng cùng --er.')
        prune_basic_er_edges(graph, nodes)
    if open_strokes:
        # A bend in the extracted graph needs stronger evidence because two
        # unrelated notebook lines can appear to form one right-angle wire.
        graph = trace_open_stroke_edges(nodes, connector_binary, graph,
                                        elbow_min_support=.65)
        if blue_ink:
            graph = trace_outer_left_returns(nodes, binary, graph)
            graph = trace_outer_right_returns(nodes, binary, graph)
            graph = trace_inner_left_returns(nodes, binary, graph)
            graph = trace_parallel_decision_return(nodes, binary, graph)
        else:
            graph = trace_outer_left_returns(nodes, binary, graph)
        align_open_stroke_centers(nodes, graph)
    if filled_blue_boxes:
        graph = trace_filled_box_left_returns(nodes, image, graph)
    elif uml and not (open_strokes or palette_mode):
        graph = trace_bottom_bus_returns(nodes, image, graph)
    if hybrid_strokes and ruled_photo:
        graph = refine_handdrawn_edges(image, nodes, graph)
    direction_scale= min(connector_binary.shape) if uml and min(connector_binary.shape)<300 else 500 if uml else None
    edges = orient_edges(nodes, graph, connector_binary, _scale=direction_scale)
    if filled_blue_boxes:
        edges = orient_tilted_blue_boxes(image, connector_binary, nodes, graph,
                                         edges, direction_scale)
    if er:
        for edge in edges:
            edge['direction'] = 'unknown'
    if uml and infer_topology and open_strokes and blue_ink:
        infer_routed_flow(nodes, graph, edges)
    elif uml and (min(connector_binary.shape)<240 or infer_topology) and graph.number_of_edges():
        # Separate graph-based flow inference from visually detected heads.
        # It is useful on tiny diagrams, but is explicitly marked as inferred.
        inferred=[]
        by_id={node['id']:node for node in nodes}
        cycle_edges=set()
        for cycle in nx.cycle_basis(graph):
            if len(cycle)<3: continue
            candidates=[]
            for reverse in (False,True):
                order=list(reversed(cycle)) if reverse else cycle
                score=0
                pairs=[]
                for i,a in enumerate(order):
                    b=order[(i+1)%len(order)]
                    na,nb=by_id[a],by_id[b]
                    dy=nb['center'][1]-na['center'][1]
                    if dy>0: score+=2
                    elif dy<0: score-=2
                    if na['shape']=='diamond': score+=3
                    pairs.append((a,b))
                candidates.append((score,pairs))
            pairs=max(candidates,key=lambda item:item[0])[1]
            cycle_edges.update(tuple(sorted(pair)) for pair in pairs)
            inferred.extend(pairs)
        known={tuple(sorted((e['from'],e['to']))) for e in edges if e['direction']=='arrowhead'}
        assigned={tuple(sorted(pair)) for pair in inferred}
        for a,b in graph.edges():
            key=tuple(sorted((a,b)))
            if key in known or key in assigned: continue
            na,nb=by_id[a],by_id[b]
            if na['shape']=='diamond' and nb['shape']!='diamond': pair=(a,b)
            elif nb['shape']=='diamond' and na['shape']!='diamond': pair=(b,a)
            elif na['center'][1]!=nb['center'][1]: pair=(a,b) if na['center'][1]<nb['center'][1] else (b,a)
            else: continue
            inferred.append(pair)
        inferred_map={tuple(sorted(pair)):pair for pair in inferred}
        for edge in edges:
            key=tuple(sorted((edge['from'],edge['to'])))
            if key in inferred_map:
                edge['visual_direction']=edge['direction']
                edge['inferred_from'],edge['inferred_to']=inferred_map[key]
                edge['direction_basis']='graph_topology'
    if uml and infer_topology:
        for edge in edges:
            if 'flow_from' in edge:
                continue
            visual = edge['direction'] == 'arrowhead'
            inferred = 'inferred_from' in edge
            if visual and inferred and (edge['from'],edge['to']) != (edge['inferred_from'],edge['inferred_to']):
                edge['flow_basis'] = 'conflict'
                continue
            if visual:
                edge['flow_from'],edge['flow_to'] = edge['from'],edge['to']
                edge['flow_basis'] = 'arrowhead'
            elif inferred:
                edge['flow_from'],edge['flow_to'] = edge['inferred_from'],edge['inferred_to']
                edge['flow_basis'] = 'graph_topology'
    if (uml and infer_topology and graph.number_of_nodes()>0 and nx.is_tree(graph) and
            any(wire.get('detection')=='colored_bottom_return_bus'
                for wire in graph.graph.get('return_wires',[]))):
        starts=[node for node in nodes if node['shape']=='oval' and
                node['center'][1]==min(item['center'][1] for item in nodes)]
        if len(starts)==1:
            rooted={(min(a,b),max(a,b)):(a,b)
                    for a,b in nx.bfs_edges(graph,starts[0]['id'])}
            for edge in edges:
                pair=rooted.get((min(edge['from'],edge['to']),
                                 max(edge['from'],edge['to'])))
                if pair:
                    edge['visual_direction']=edge['direction']
                    edge['inferred_from'],edge['inferred_to']=pair
                    edge['flow_from'],edge['flow_to']=pair
                    edge['flow_basis']='graph_topology'
    for edge in edges:
        attrs = graph.get_edge_data(edge['from'], edge['to']) or {}
        if attrs.get('route'):
            route = attrs['route']
            source_center = graph.nodes[edge['from']]['center']
            if np.linalg.norm(np.asarray(route[-1])-source_center) < np.linalg.norm(np.asarray(route[0])-source_center):
                route = list(reversed(route))
            edge['route'] = route
            edge['detection'] = attrs['detection']
    if (_rotation_retry and uml and adaptive and not (filled_blue_boxes or open_strokes or
         hybrid_strokes or node_hints is not None) and image.shape[1]>image.shape[0]*1.2 and
         len(nodes)<5):
        choices=[]
        for rotation in (cv2.ROTATE_90_COUNTERCLOCKWISE,cv2.ROTATE_90_CLOCKWISE):
            candidate=extract_graph(cv2.rotate(image,rotation),uml=uml,er=er,
                                    graph_mode=graph_mode,adaptive=adaptive,
                                    close_gaps=close_gaps,infer_topology=infer_topology,
                                    ruled_photo=ruled_photo,blue_ink=blue_ink,
                                    _rotation_retry=False)
            _,other_nodes,other_graph,other_edges=candidate
            downward=sum(edge['direction']=='arrowhead' and
                         other_graph.nodes[edge['from']]['center'][1]<
                         other_graph.nodes[edge['to']]['center'][1]
                         for edge in other_edges)
            upward=sum(edge['direction']=='arrowhead' and
                       other_graph.nodes[edge['from']]['center'][1]>
                       other_graph.nodes[edge['to']]['center'][1]
                       for edge in other_edges)
            choices.append(((len(other_nodes),other_graph.number_of_edges(),downward-upward),
                            rotation,candidate))
        best=max(choices,key=lambda item:item[0])
        if best[0][0]>=len(nodes)+2 and best[0][1]>=graph.number_of_edges():
            return unrotate_extraction(best[2],image.shape,best[1])
    return binary, nodes, graph, edges


def extract_graph_selected(image: np.ndarray, *, auto_preprocess: bool = False,
                           digital_filled: bool = False, **options):
    """Retry a sparse UML graph with local thresholding without using labels."""
    if auto_preprocess and (not options.get('uml') or options.get('adaptive') or
                            options.get('close_gaps') or options.get('open_strokes') or
                            options.get('node_hints') is not None):
        raise ValueError('--auto-preprocess chỉ dùng với --uml, không dùng cùng --adaptive, --close-gaps, --open-strokes hoặc --node-hints.')
    if digital_filled:
        filled = extract_filled_diagram(image)
        if filled is None:
            raise ValueError('Chưa tìm được đồ thị liên thông từ các vùng tô màu.')
        _, nodes, graph, _ = filled
        return (*filled, dict(requested=False, tried=False, selected='filled_color',
                              base_nodes=len(nodes), base_edges=graph.number_of_edges()))
    original = extract_graph(image, **options)
    _, nodes, graph, _ = original
    selected = 'adaptive_close_gaps' if options.get('adaptive') and options.get('close_gaps') else ('adaptive' if options.get('adaptive') else 'close_gaps' if options.get('close_gaps') else 'otsu')
    info = dict(requested=auto_preprocess, tried=False, selected=selected,
                base_nodes=len(nodes), base_edges=graph.number_of_edges())
    if not auto_preprocess:
        return (*original, info)
    sparse = (len(nodes) < 2 or
              (graph.number_of_edges() < max(1, len(nodes)-1) and
               not nx.is_connected(graph)))
    if not sparse:
        return (*original, info)
    candidate = extract_graph(image, **dict(options, adaptive=True, close_gaps=True))
    _, proposed_nodes, proposed_graph, _ = candidate
    info.update(tried=True, candidate_nodes=len(proposed_nodes),
                candidate_edges=proposed_graph.number_of_edges())
    unknown = sum(node['shape'] == 'unknown' for node in proposed_nodes)
    plausible = (len(proposed_nodes) >= max(5, len(nodes)+3) and
                 proposed_graph.number_of_edges() >= len(proposed_nodes)-1 and
                 proposed_graph.number_of_edges() <= len(proposed_nodes)+3 and
                 nx.is_connected(proposed_graph) and
                 unknown <= max(1, round(len(proposed_nodes)*.2)))
    if plausible:
        info['selected'] = 'adaptive_close_gaps'
        return (*candidate, info)
    return (*original, info)


def run(input_path: Path, output_dir: Path, *, quiet: bool = False, uml: bool = False,
        photo: bool = False, er: bool = False, graph_mode: bool = False,
        adaptive: bool = False, close_gaps: bool = False,
        infer_topology: bool = False, open_strokes: bool = False,
        remove_rules: bool = False, hybrid_strokes: bool = False,
        node_hints_path: Path | None = None,
        auto_preprocess: bool = False,
        rotate: int = 0, crop: tuple[int, int, int, int] | None = None,
        er_basic_structure: bool = False, blue_ink: bool = False,
        blue_ink_saturation: int = 14, digital_upscale: int = 1, digital_straight: bool = False,
        digital_filled: bool = False) -> dict:
    if sum((uml, er, graph_mode)) > 1:
        raise ValueError('Chỉ chọn một chế độ ký hiệu: --uml, --er hoặc --graph.')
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
    if auto_preprocess and (not uml or adaptive or close_gaps or open_strokes or node_hints_path is not None):
        raise ValueError('--auto-preprocess chỉ dùng với --uml, không dùng cùng --adaptive, --close-gaps, --open-strokes hoặc --node-hints.')
    if node_hints_path is not None and (open_strokes or er or graph_mode or photo):
        raise ValueError('--node-hints chỉ dùng với ảnh gốc và chế độ sơ đồ khối.')
    image = read_image(input_path)
    if digital_upscale not in (1, 2) or (digital_upscale != 1 and photo):
        raise ValueError('Phóng to ảnh số chỉ hỗ trợ hệ số 2 và không dùng cùng --photo.')
    original_image = image if digital_upscale == 2 else None
    if digital_upscale == 2:
        image = cv2.resize(image, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    node_hints = None
    if node_hints_path is not None:
        data = json.loads(node_hints_path.read_text(encoding='utf-8'))
        if data.get('image') != input_path.name or data.get('size') != list(image.shape[1::-1]):
            raise ValueError('Tên ảnh hoặc kích thước trong --node-hints không khớp ảnh đầu vào.')
        node_hints = data['nodes']
        seen = set()
        height, width = image.shape[:2]
        for hint in node_hints:
            x, y, w, h = hint['bbox']
            if (not isinstance(hint['id'], int) or hint['id'] in seen or
                    hint['shape'] not in ('oval', 'rectangle', 'diamond', 'parallelogram', 'unknown') or
                    not all(isinstance(v, int) for v in (x, y, w, h)) or
                    x < 0 or y < 0 or w <= 0 or h <= 0 or x+w > width or y+h > height):
                raise ValueError('Nút trong --node-hints không hợp lệ.')
            seen.add(hint['id'])
    raw_image = image if photo else None
    photo_info = None
    if photo:
        source_size = list(image.shape[1::-1])
        image = orient_and_crop(image, rotate, crop)
        page_input = image
        image, photo_info = prepare_photo(image, remove_rules=remove_rules,
                                          blue_ink=blue_ink,
                                          blue_ink_saturation=blue_ink_saturation)
        photo_info.update(source_size=source_size,
                          input_rotation_degrees=rotate,
                          input_crop=list(crop) if crop is not None else None,
                          input_size=list(page_input.shape[1::-1]))
    output_dir.mkdir(parents=True, exist_ok=True)
    started = perf_counter()
    binary, nodes, graph, edges, auto_info = extract_graph_selected(image, uml=uml, er=er,
                                                graph_mode=graph_mode, adaptive=adaptive,
                                                close_gaps=close_gaps,
                                                infer_topology=infer_topology,
                                                open_strokes=open_strokes,
                                                hybrid_strokes=hybrid_strokes,
                                                ruled_photo=bool(photo_info and photo_info['ruled_lines_removed']),
                                                node_hints=node_hints,
                                                er_basic_structure=er_basic_structure,
                                                blue_ink=blue_ink,
                                                weak_top_oval=photo_info.get('blue_ink_top_oval_proposal') if photo_info else None,
                                                auto_preprocess=auto_preprocess,
                                                digital_filled=digital_filled)
    if digital_straight:
        graph, edges = trace_straight_arrows(image, nodes)
    if digital_upscale == 2:
        def shrink(point):
            return [round(value / 2) for value in point]
        for node in nodes:
            node['bbox'] = shrink(node['bbox'])
            node['center'] = shrink(node['center'])
            graph.nodes[node['id']]['center'] = node['center']
            if 'bbox' in graph.nodes[node['id']]:
                graph.nodes[node['id']]['bbox'] = node['bbox']
        for _, _, attrs in graph.edges(data=True):
            if attrs.get('route'):
                attrs['route'] = [shrink(point) for point in attrs['route']]
        for edge in edges:
            if edge.get('route'):
                edge['route'] = [shrink(point) for point in edge['route']]
        for wire in graph.graph.get('return_wires', []):
            wire['route'] = [shrink(point) for point in wire['route']]
        image = original_image
        binary = cv2.resize(binary, image.shape[1::-1], interpolation=cv2.INTER_NEAREST)
        if uml and infer_topology:
            trace_digital_routes(image, nodes, graph, edges)
            by_id = {node['id']: node for node in nodes}
            for edge in edges:
                routed_arrow = edge.pop('routed_arrow', None)
                if routed_arrow is not None:
                    source, target = routed_arrow
                    if edge['from'] != source:
                        edge['route'].reverse()
                    edge.update({'from': source, 'to': target, 'direction': 'arrowhead',
                                 'flow_from': source, 'flow_to': target, 'flow_basis': 'arrowhead'})
                    for key in ('inferred_from', 'inferred_to', 'direction_basis', 'visual_direction'):
                        edge.pop(key, None)
                    continue
                first, second = by_id[edge['from']], by_id[edge['to']]
                a, b = first['id'], second['id']
                ax, ay = first['center']
                bx, by = second['center']
                overlap = max(0, min(first['bbox'][0]+first['bbox'][2],
                                     second['bbox'][0]+second['bbox'][2]) -
                                  max(first['bbox'][0], second['bbox'][0]))
                pair = None
                if overlap >= min(first['bbox'][2], second['bbox'][2])*.4 and abs(ay-by)>8:
                    pair = (a,b) if ay<by else (b,a)
                elif first['shape']=='diamond' and second['shape']!='diamond':
                    pair = (a,b)
                elif second['shape']=='diamond' and first['shape']!='diamond':
                    pair = (b,a)
                if pair is None:
                    continue
                if edge['direction']=='arrowhead' and (edge['from'],edge['to'])!=pair:
                    edge['visual_direction']='conflicting_arrowhead'
                    edge['direction']='unknown'
                edge['flow_from'],edge['flow_to'] = pair
                edge['flow_basis'] = ('arrowhead' if edge['direction']=='arrowhead' else
                                      'graph_topology')
                edge['inferred_from'],edge['inferred_to'] = pair
    if uml and (digital_upscale == 2 or digital_straight):
        mark_rounded_boxes(image, nodes, graph)
    processing_ms = round((perf_counter() - started) * 1000, 2)
    summary = analyze_graph(graph)
    return_wires = graph.graph.get('return_wires', [])
    visible_returns = [dict(wire, direction='arrowhead') for wire in return_wires
                       if wire.get('flow_basis') == 'arrowhead']
    summary['return_wire_count'] = len(return_wires)
    edge_instances=detect_edge_instances(nodes,binary) if graph_mode else None
    if graph_mode:
        summary['edge_instance_count']=len(edge_instances)
        summary['parallel_extra_edges']=len(edge_instances)-len({(e['source'],e['target']) for e in edge_instances})
        summary['self_loop_count']=sum(e['kind']=='self_loop' for e in edge_instances)
    if er:
        role_by_shape = {'rectangle': 'entity_candidate', 'diamond': 'relationship_candidate',
                         'oval': 'attribute_candidate'}
        for node in nodes:
            node['er_role'] = role_by_shape.get(node['shape'], 'unclassified')
        summary['diagram_type'] = 'entity_relationship'
        summary['warnings'] = [w for w in summary['warnings']
                               if 'chu trình vô hướng' not in w and 'mũi tên' not in w]
        summary['note'] = 'ER mode: rectangles are entity candidates, diamonds are relationship candidates, and ovals are attribute candidates. Edges are undirected; names/cardinalities are not recognized.'
        summary['er_rejected_edges'] = len(graph.graph.get('er_rejected_edges', []))
        if er_basic_structure:
            summary['warnings'].append('Đã lọc cạnh theo ER cơ bản; thuộc tính phức hợp hoặc thuộc tính của quan hệ có thể bị loại nhầm. Xem er_rejected_edges trong result.json.')
            summary['er_attribute_review_ids'] = [node['id'] for node in nodes
                                                  if node['shape'] == 'oval' and graph.degree(node['id']) != 1]
            if summary['er_attribute_review_ids']:
                summary['warnings'].append('Một số thuộc tính có số cạnh khác 1; kiểm tra er_attribute_review_ids trên connections.png.')
    if photo and not photo_info['page_rectified']:
        summary['warnings'].append('Không tìm thấy đủ mép trang giấy; ảnh chưa được nắn phối cảnh. Hãy kiểm tra ảnh chụp, dùng --rotate/--crop khi giấy bị cắt, hoặc chụp lại thấy rõ bốn góc.')
    if photo and photo_info['possibly_blurred']:
        summary['warnings'].append('Ảnh có thể bị mờ; hãy xem ảnh gốc và ảnh sau xử lý trước khi tin vào ký hiệu hoặc mũi tên.')
    if photo and photo_info['ruled_paper']:
        summary['warnings'].append('Phát hiện giấy kẻ ngang; các dòng kẻ có thể tạo ký hiệu và cạnh giả. Hãy kiểm tra ảnh detected.png và connections.png trước khi dùng kết quả.')
    if photo and photo_info['ruled_lines_removed']:
        summary['warnings'].append('Đã thử giảm dòng kẻ ngang; một số nét nối thật có thể bị xóa. Hãy đối chiếu original.png với ảnh gốc và kiểm tra connections.png.')
    if uml and not adaptive and not close_gaps and summary['node_count'] < 4 and not summary['connected']:
        summary['warnings'].append('Phát hiện rất ít ký hiệu trên ảnh rời rạc; với sơ đồ viết tay nét mảnh, hãy thử --adaptive --close-gaps và kiểm tra lại detected.png.')
    if auto_info['requested'] and auto_info['selected'] == 'adaptive_close_gaps':
        summary['warnings'].append('Tự chọn ngưỡng thích nghi và nối khe hở vì đồ thị Otsu rời rạc; hãy kiểm tra detected.png trước khi dùng kết quả.')
    summary['arrowhead_edges'] = sum(edge['direction'] == 'arrowhead' for edge in edges) + len(visible_returns)
    summary['unknown_direction_edges'] = len(edges) + len(visible_returns) - summary['arrowhead_edges']
    summary['topology_inferred_edges'] = sum(edge.get('direction_basis') == 'graph_topology' for edge in edges)
    direction_conflicts = [dict(visual_from=edge['from'],visual_to=edge['to'],
                                inferred_from=edge['inferred_from'],
                                inferred_to=edge['inferred_to'])
                           for edge in edges
                           if edge.get('direction_basis') == 'graph_topology' and
                           edge['direction'] == 'arrowhead' and
                           (edge['from'],edge['to']) != (edge['inferred_from'],edge['inferred_to'])]
    summary['topology_visual_conflicts'] = len(direction_conflicts)
    if direction_conflicts:
        summary['warnings'].append('Có hướng đầu mũi tên mâu thuẫn với hướng suy ra từ cấu trúc; hãy xem bảng cạnh cần kiểm tra.')
    directed_graph, direction_summary = analyze_directions(graph.nodes(), edges + visible_returns)
    summary.update({key: value for key, value in direction_summary.items() if key != 'known_direction_adjacency'})
    if not er:
        summary['flow_structure'] = check_simple_flowchart(graph, directed_graph, direction_summary['direction_complete'])
    if uml and infer_topology:
        flow_graph = nx.DiGraph()
        flow_graph.add_nodes_from(graph.nodes())
        flow_graph.add_edges_from((edge['flow_from'],edge['flow_to']) for edge in edges
                                  if 'flow_from' in edge)
        flow_graph.add_edges_from((wire['from'],wire['to']) for wire in return_wires)
        complete_flow = bool(edges) and all('flow_from' in edge for edge in edges)
        flow_check = check_simple_flowchart(graph,flow_graph,complete_flow)
        summary['flow_hypothesis'] = {
            'complete': complete_flow,
            'status': flow_check['status'],
            'issues': flow_check['issues'],
            'start_nodes': [int(n) for n in flow_graph if flow_graph.in_degree(n) == 0
                            and flow_graph.out_degree(n) > 0] if complete_flow else None,
            'end_nodes': [int(n) for n in flow_graph if flow_graph.out_degree(n) == 0
                          and flow_graph.in_degree(n) > 0] if complete_flow else None,
            'cycle_count': len(list(nx.simple_cycles(flow_graph))) if complete_flow else None,
            'visual_edge_count': sum(edge.get('flow_basis') == 'arrowhead' for edge in edges)+len(visible_returns),
            'inferred_edge_count': sum(edge.get('flow_basis') == 'graph_topology' for edge in edges)+len(return_wires)-len(visible_returns),
            'conflict_edge_count': sum(edge.get('flow_basis') == 'conflict' for edge in edges),
            'edge_count': flow_graph.number_of_edges(),
            'adjacency': {str(n): sorted(int(v) for v in flow_graph.successors(n))
                          for n in flow_graph.nodes()},
            'note': 'Đây là giả thuyết hướng đi dựa trên bố cục và cấu trúc đồ thị; cạnh không có đầu mũi tên vẫn cần kiểm tra.'}
    result = {"image": input_path.name, "recognition_mode": "graph" if graph_mode else "er" if er else "uml" if uml else "simple", "preprocessing_mode": "filled_color" if digital_filled else "adaptive" if auto_info['selected'] in ('adaptive','adaptive_close_gaps') else "otsu", "gap_closing": auto_info['selected'] in ('close_gaps','adaptive_close_gaps'), "auto_preprocessing": auto_info, "open_strokes": open_strokes, "hybrid_strokes": hybrid_strokes, "node_source": "manual_hints" if node_hints is not None else "automatic", "topology_inference_requested": infer_topology, "er_basic_structure": er_basic_structure, "er_rejected_edges": graph.graph.get('er_rejected_edges', []), "photo_preprocessing": photo_info, "directed": False, "nodes": nodes,
              "edges": edges,
              "return_wires": return_wires,
              "direction_conflicts": direction_conflicts,
              "edge_instances": edge_instances,
              "adjacency": {str(n): sorted(int(v) for v in graph.neighbors(n)) for n in graph.nodes()},
              "known_direction_adjacency": direction_summary['known_direction_adjacency'],
              "processing_ms": processing_ms,
              "summary": summary}
    (output_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    ids = sorted(graph.nodes())
    with (output_dir / "adjacency.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["id", *ids])
        for source in ids:
            writer.writerow([source, *(int(graph.has_edge(source, target)) for target in ids)])
    if uml and infer_topology:
        with (output_dir / "flow_adjacency.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["id", *ids])
            for source in ids:
                writer.writerow([source, *(int(flow_graph.has_edge(source, target)) for target in ids)])
        with (output_dir / "flow_edges.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["from", "to", "basis", "visual_direction"])
            writer.writerows((edge['flow_from'], edge['flow_to'], edge['flow_basis'],
                              edge['direction']) for edge in edges if 'flow_from' in edge)
            writer.writerows((wire['from'], wire['to'], wire.get('flow_basis', 'graph_topology'),
                              'arrowhead' if wire.get('flow_basis') == 'arrowhead' else 'unknown')
                             for wire in return_wires)
    if er:
        with (output_dir / "nodes.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["id", "role", "shape", "center_x", "center_y", "x", "y", "width", "height"])
            for node in nodes:
                x, y, width, height = node['bbox']
                writer.writerow([node['id'], node['er_role'], node['shape'], *node['center'], x, y, width, height])
        with (output_dir / "edges.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["source", "target", "direction"])
            writer.writerows([edge['from'], edge['to'], 'undirected'] for edge in edges)
    write_image(output_dir / "binary.png", 255 - binary)
    if photo:
        write_image(output_dir / "raw_input.png", raw_image)
        write_image(output_dir / "page_selection.png", draw_page_selection(page_input,photo_info))
    write_image(output_dir / "original.png", image)
    preview = image.copy()
    er_colors = {'entity_candidate': (40, 90, 230), 'relationship_candidate': (30, 190, 230),
                 'attribute_candidate': (210, 90, 170), 'unclassified': (30, 30, 230)}
    for node in nodes:
        x, y, w, h = node["bbox"]
        color = er_colors.get(node.get('er_role'), (0, 180, 0)) if er else (0, 180, 0)
        cv2.rectangle(preview, (x, y), (x + w, y + h), color, 2)
        cv2.putText(preview, f'{node["id"]}:{node["shape"]}', (x, max(18, y - 5)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 220), 1, cv2.LINE_AA)
    if er:
        legend = [('Thực thể?', 'entity_candidate'), ('Quan hệ?', 'relationship_candidate'),
                  ('Thuộc tính?', 'attribute_candidate'), ('Chưa phân loại', 'unclassified')]
        for row, (label, role) in enumerate(legend):
            y = 28 + row * 25
            cv2.rectangle(preview, (12, y - 13), (30, y + 3), er_colors[role], -1)
            cv2.putText(preview, label, (38, y), cv2.FONT_HERSHEY_SIMPLEX, .48,
                        (20, 20, 20), 1, cv2.LINE_AA)
    write_image(output_dir / "detected.png", preview)
    write_image(output_dir / "connections.png", draw_connections(image, nodes, graph))
    if uml and infer_topology:
        display_edges = [*edges,*[dict(wire, flow_from=wire['from'],
                                      flow_to=wire['to'],
                                      flow_basis=wire.get('flow_basis', 'graph_topology')) for wire in return_wires]]
        write_image(output_dir / "directed_connections.png",
                    draw_direction_hypotheses(image, nodes, graph, display_edges))
    write_image(output_dir / "graph.png", draw_graph(graph))
    export = nx.Graph()
    for n, attrs in graph.nodes(data=True):
        node_data = {'shape': attrs['shape'], 'x': int(attrs['center'][0]), 'y': int(attrs['center'][1])}
        if er:
            node_data['er_role'] = role_by_shape.get(attrs['shape'], 'unclassified')
        export.add_node(n, **node_data)
    for edge in edges:
        attrs = {'direction': edge['direction']}
        if edge['direction'] == 'arrowhead':
            attrs.update(inferred_source=edge['from'], inferred_target=edge['to'])
        export.add_edge(edge['from'], edge['to'], **attrs)
    nx.write_graphml(export, str(output_dir / "graph.graphml"))
    if graph_mode:
        multigraph=nx.MultiGraph()
        for node in nodes:
            multigraph.add_node(node['id'],shape=node['shape'],x=node['center'][0],y=node['center'][1])
        for index,edge in enumerate(edge_instances):
            multigraph.add_edge(edge['source'],edge['target'],key=index,kind=edge['kind'])
        nx.write_graphml(multigraph,str(output_dir/'multigraph.graphml'))
    for n, attrs in graph.nodes(data=True):
        directed_graph.nodes[n].update(shape=attrs['shape'], x=int(attrs['center'][0]), y=int(attrs['center'][1]))
    nx.write_graphml(directed_graph, str(output_dir / "detected_directions.graphml"))
    if uml and infer_topology:
        flow_export = nx.DiGraph()
        for n, attrs in graph.nodes(data=True):
            flow_export.add_node(n, shape=attrs['shape'],
                                 x=int(attrs['center'][0]), y=int(attrs['center'][1]))
        for edge in edges:
            if 'flow_from' in edge:
                flow_export.add_edge(edge['flow_from'],edge['flow_to'],
                                     basis=edge['flow_basis'])
        for wire in return_wires:
            flow_export.add_edge(wire['from'],wire['to'],basis=wire.get('flow_basis', 'graph_topology'))
        nx.write_graphml(flow_export, str(output_dir / 'flow_hypothesis.graphml'))
    if any('inferred_from' in edge for edge in edges):
        inferred_graph=nx.DiGraph()
        for n,attrs in graph.nodes(data=True):
            inferred_graph.add_node(n,shape=attrs['shape'],x=int(attrs['center'][0]),y=int(attrs['center'][1]))
        for edge in edges:
            if 'inferred_from' in edge:
                inferred_graph.add_edge(edge['inferred_from'],edge['inferred_to'],basis='graph_topology',
                                        visual_direction=edge.get('visual_direction',edge['direction']))
            elif edge['direction']=='arrowhead':
                inferred_graph.add_edge(edge['from'],edge['to'],basis='visual_arrowhead',visual_direction='arrowhead')
        nx.write_graphml(inferred_graph,str(output_dir/'inferred_directions.graphml'))
    write_report(result, output_dir)
    if not quiet:
        print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
        print(f"Kết quả chi tiết: {output_dir / 'result.json'}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Nhận dạng ký hiệu sơ đồ đơn giản dựa trên đồ thị")
    parser.add_argument("image", type=Path, help="Đường dẫn ảnh sơ đồ")
    parser.add_argument("--output", type=Path, help="Thư mục lưu kết quả; mặc định tạo thư mục riêng trong results/")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--uml", action="store_true", help="Nhận ký hiệu UML nhỏ và lọc khung tài liệu")
    parser.add_argument("--photo", action="store_true", help="Nắn trang giấy và cân bằng ánh sáng ảnh chụp")
    parser.add_argument("--rotate", type=int, choices=(0,90,180,270), default=0,
                        help="Xoay ảnh chụp theo chiều kim đồng hồ trước khi tìm trang (độ)")
    parser.add_argument("--crop", type=int, nargs=4, metavar=("X","Y","RONG","CAO"),
                        help="Cắt vùng sơ đồ theo tọa độ ảnh sau xoay, trước khi tìm trang")
    parser.add_argument("--remove-rules", action="store_true", help="Thử giảm dòng kẻ ngang trên ảnh giấy có dòng; có thể làm mất nét nối")
    parser.add_argument("--blue-ink", action="store_true",
                        help="Tách nét bút xanh/tím khỏi giấy ô ly nhạt trên ảnh chụp")
    parser.add_argument("--blue-ink-saturation", type=int, default=14,
                        help="Ngưỡng bão hòa bút xanh (8–80); tăng khi lưới ô ly còn đậm")
    parser.add_argument("--adaptive", action="store_true", help="Dùng ngưỡng thích nghi cho nét mảnh hoặc ánh sáng không đều")
    parser.add_argument("--auto-preprocess", action="store_true", help="Thử ngưỡng thích nghi và nối khe hở khi đồ thị UML ban đầu quá rời rạc")
    parser.add_argument("--close-gaps", action="store_true", help="Nối khe hở nhỏ trên viền ký hiệu sau khi nhị phân hóa")
    parser.add_argument("--open-strokes", action="store_true", help="Thử dò ký hiệu nét hở bằng mẫu hình học trên ảnh phác thảo tương phản cao")
    parser.add_argument("--hybrid-strokes", action="store_true", help="Thử bổ sung khung chữ nhật nét hở vào kết quả UML")
    parser.add_argument("--node-hints", type=Path, help="JSON khung ký hiệu chỉnh tay để kiểm tra riêng phần đồ thị")
    parser.add_argument("--infer-topology", action="store_true", help="Thử suy luận hướng UML từ cấu trúc đồ thị và báo riêng với mũi tên")
    mode.add_argument("--er", action="store_true", help="Nhận dạng sơ đồ thực thể–liên kết (ER), đồ thị cạnh vô hướng")
    parser.add_argument("--er-basic-structure", action="store_true",
                        help="Thử lọc cạnh oval–oval và oval–hình thoi cho sơ đồ ER cơ bản")
    mode.add_argument("--graph", action="store_true", help="Nhận dạng đồ thị gồm các đỉnh oval tương tự nhau và cạnh nối")
    args = parser.parse_args()
    run(args.image, args.output if args.output is not None else default_output_path(args.image),
        uml=args.uml, photo=args.photo, er=args.er, graph_mode=args.graph,
        adaptive=args.adaptive, close_gaps=args.close_gaps,
        infer_topology=args.infer_topology, open_strokes=args.open_strokes,
        hybrid_strokes=args.hybrid_strokes,
        auto_preprocess=args.auto_preprocess,
        remove_rules=args.remove_rules,
        node_hints_path=args.node_hints,
        rotate=args.rotate, crop=tuple(args.crop) if args.crop is not None else None,
        er_basic_structure=args.er_basic_structure,
        blue_ink=args.blue_ink, blue_ink_saturation=args.blue_ink_saturation)
