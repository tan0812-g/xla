"""Đặc trưng cấu trúc và ảnh đồ thị, độc lập với bộ phát hiện ảnh."""
import cv2
import networkx as nx
import numpy as np
from graph_templates import recognize_template


def analyze_graph(graph):
    count = len(graph)
    connected = bool(count) and nx.is_connected(graph)
    cycles = nx.cycle_basis(graph)
    # Hướng này chỉ là quy ước bố cục, chưa phải hướng đọc từ đầu mũi tên.
    downward = {n: 0 for n in graph}
    horizontal = 0
    for a, b in graph.edges:
        ya, yb = graph.nodes[a]['center'][1], graph.nodes[b]['center'][1]
        if ya == yb:
            horizontal += 1
        else:
            downward[a if ya < yb else b] += 1
    branches = [n for n, degree in downward.items() if degree > 1]
    # Nhánh cũng có thể chạy ngang: hai cạnh rời khỏi cùng một phía của nút.
    for n in graph:
        if n in branches or graph.degree(n) < 2:
            continue
        if graph.nodes[n].get('shape') == 'diamond' and graph.degree(n) >= 3:
            branches.append(n)
            continue
        if graph.degree(n) == 2:
            neighbors = list(graph.neighbors(n))
            center = np.array(graph.nodes[n]['center'], dtype=float)
            a, b = (np.array(graph.nodes[v]['center'], dtype=float) - center for v in neighbors)
            cosine = np.dot(a, b) / max(np.linalg.norm(a) * np.linalg.norm(b), 1)
            if cosine > 0.1:
                branches.append(n)
    branches.sort()
    if not count:
        category = 'empty'
    elif not connected:
        category = 'disconnected'
    elif cycles:
        category = 'undirected_cycle'
    elif any(graph.nodes[n].get('shape') == 'diamond' for n in branches):
        category = 'decision_layout'
    elif branches:
        category = 'branching_layout'
    elif max(dict(graph.degree()).values()) <= 2:
        category = 'linear' if count > 1 else 'single_symbol'
    else:
        category = 'tree'
    warnings = []
    if not count:
        warnings.append('Không tìm thấy ký hiệu: hãy kiểm tra ảnh đầu vào và nét viền.')
    if count and not connected:
        warnings.append('Có ký hiệu rời nhau hoặc đường nối chưa được phát hiện.')
    if any(attrs.get('shape') == 'unknown' for _,attrs in graph.nodes(data=True)):
        warnings.append('Có ký hiệu chưa xác định được loại hình.')
    if cycles:
        warnings.append('Có chu trình vô hướng; chưa thể xác nhận vòng lặp điều khiển.')
    shape_counts = {shape:sum(attrs.get('shape') == shape for _,attrs in graph.nodes(data=True))
                    for shape in sorted({attrs.get('shape','unknown') for _,attrs in graph.nodes(data=True)})}
    centers = np.array([attrs['center'] for _, attrs in graph.nodes(data=True)], dtype=float) if count else np.zeros((0,2))
    layout_axis = 'horizontal' if count > 1 and np.ptp(centers[:,0]) > np.ptp(centers[:,1]) else 'vertical'
    return dict(node_count=count, edge_count=graph.number_of_edges(),
                template_recognition=recognize_template(graph),
                connected=connected, diagram_type=category,
                cycle_count=len(cycles), branch_nodes=branches,
                shape_counts=shape_counts,
                horizontal_edges=horizontal,
                degrees={str(n): int(d) for n, d in graph.degree()},
                warnings=warnings,
                directed=False, layout_axis=layout_axis,
                note='Branch detection uses node positions. Arrowheads are detected on simple vertical edges and on horizontal edges after rotation; unknown edges remain undirected. Undirected cycles do not establish control-flow loops.')


def analyze_directions(node_ids, edges):
    """Chỉ phân tích các cung có đầu mũi tên; không điền hướng cho cạnh chưa rõ."""
    directed = nx.DiGraph()
    directed.add_nodes_from(node_ids)
    known = [edge for edge in edges if edge['direction'] == 'arrowhead']
    unknown = [edge for edge in edges if edge['direction'] != 'arrowhead']
    directed.add_edges_from((edge['from'], edge['to']) for edge in known)
    complete = bool(edges) and not unknown
    cycles = list(nx.simple_cycles(directed))
    return directed, {
        'direction_complete': complete,
        'known_direction_edges': len(known),
        'unknown_direction_edges': len(unknown),
        'known_direction_adjacency': {str(node): sorted(int(v) for v in directed.successors(node))
                                      for node in directed.nodes()},
        'flow_start_nodes': ([int(node) for node in directed if directed.in_degree(node) == 0
                              and directed.out_degree(node) > 0] if complete else None),
        'flow_end_nodes': ([int(node) for node in directed if directed.out_degree(node) == 0
                            and directed.in_degree(node) > 0] if complete else None),
        'directed_cycle_count': len(cycles) if cycles or complete else None,
    }


def check_simple_flowchart(graph, directed, direction_complete):
    """Kiểm tra một số luật sơ đồ khối đơn giản khi tất cả cạnh có hướng."""
    if not direction_complete:
        return {'status': 'not_checked', 'issues': ['Còn cạnh chưa rõ hướng hoặc không có cạnh để kiểm tra.']}
    issues = []
    starts = [node for node in directed if directed.in_degree(node) == 0 and directed.out_degree(node) > 0]
    ends = [node for node in directed if directed.out_degree(node) == 0 and directed.in_degree(node) > 0]
    rounded_terminals = {node for node in starts + ends
                         if graph.nodes[node].get('outline') == 'rounded_rectangle'}
    if len(starts) != 1:
        issues.append(f'Cần đúng một nút bắt đầu có đường ra; tìm thấy {len(starts)}.')
    elif (graph.nodes[starts[0]].get('shape') not in ('oval','start')
          and starts[0] not in rounded_terminals):
        issues.append(f'Nút bắt đầu {starts[0]} thiếu ký hiệu bắt đầu.')
    if not ends:
        issues.append('Không có nút kết thúc có đường vào.')
    for node in ends:
        if graph.nodes[node].get('shape') not in ('oval','end') and node not in rounded_terminals:
            issues.append(f'Nút kết thúc {node} thiếu ký hiệu kết thúc.')
    for node, attrs in graph.nodes(data=True):
        shape = attrs.get('shape')
        outgoing = directed.out_degree(node)
        if shape == 'rectangle' and node not in rounded_terminals and outgoing != 1:
            issues.append(f'Khối xử lý {node} cần một đường ra; hiện có {outgoing}.')
        elif shape == 'diamond' and outgoing < 2:
            issues.append(f'Hình thoi {node} cần ít nhất hai nhánh ra; hiện có {outgoing}.')
        elif shape == 'unknown':
            issues.append(f'Chưa xác định loại ký hiệu của nút {node}.')
    if len(starts) == 1:
        unreachable = sorted(set(graph.nodes) - {starts[0]} - nx.descendants(directed, starts[0]))
        if unreachable:
            issues.append(f'Có nút không đi tới được từ nút bắt đầu: {unreachable}.')
    return {'status': 'passes_simple_rules' if not issues else 'issues', 'issues': issues}


def draw_graph(graph, size=(1000, 700)):
    width, height = size
    canvas = np.full((height, width, 3), 255, np.uint8)
    if not graph:
        cv2.putText(canvas, 'No symbols detected', (40, 60), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,0,0), 2)
        return canvas
    raw = np.array([graph.nodes[n]['center'] for n in graph], float)
    low, high = raw.min(axis=0), raw.max(axis=0)
    positions = {}
    for n, point in zip(graph, raw):
        p = (point-low)/np.maximum(high-low, 1)
        p[high == low] = 0.5
        positions[n] = (int(130+p[0]*(width-260)), int(90+p[1]*(height-180)))
    for a,b in graph.edges:
        cv2.line(canvas, positions[a], positions[b], (100,100,100), 3, cv2.LINE_AA)
    for n in graph:
        x,y = positions[n]
        shape = graph.nodes[n]['shape']
        if shape in ('start','end'):
            cv2.circle(canvas,(x,y),18,(30,30,30),-1,cv2.LINE_AA)
            if shape=='end':
                cv2.circle(canvas,(x,y),25,(30,30,30),2,cv2.LINE_AA)
            cv2.putText(canvas,f'{n}: {shape}',(x+32,y+6),cv2.FONT_HERSHEY_SIMPLEX,.6,(30,30,30),1,cv2.LINE_AA)
            continue
        elif shape == 'oval':
            cv2.ellipse(canvas,(x,y),(105,35),0,0,360,(230,245,230),-1)
            cv2.ellipse(canvas,(x,y),(105,35),0,0,360,(40,130,40),2)
        elif shape == 'diamond':
            points = np.array([[x,y-45],[x+115,y],[x,y+45],[x-115,y]], np.int32)
            cv2.fillPoly(canvas,[points],(210,245,255))
            cv2.polylines(canvas,[points],True,(30,150,190),2)
        else:
            cv2.rectangle(canvas,(x-105,y-35),(x+105,y+35),(245,235,220),-1)
            cv2.rectangle(canvas,(x-105,y-35),(x+105,y+35),(150,90,30),2)
        cv2.putText(canvas,f'{n}: {shape}',(x-85,y+6),cv2.FONT_HERSHEY_SIMPLEX,0.6,(30,30,30),1,cv2.LINE_AA)
    return canvas


def draw_connections(image, nodes, graph):
    """Hiển thị các cạnh suy ra trên ảnh gốc; đoạn xanh là minh họa, không phải nét dò được."""
    canvas = image.copy()
    centers = {n['id']: tuple(int(v) for v in n['center']) for n in nodes}
    overlay = canvas.copy()
    width = max(2, round(min(image.shape[:2]) / 350))
    for a, b, attrs in graph.edges(data=True):
        route = attrs.get('route')
        if route:
            points = np.asarray(route, dtype=np.int32).reshape(-1, 1, 2)
            cv2.polylines(overlay, [points], False, (255, 110, 0), width * 3, cv2.LINE_AA)
        else:
            cv2.line(overlay, centers[a], centers[b], (255, 110, 0), width * 3, cv2.LINE_AA)
    for wire in graph.graph.get('return_wires', []):
        points = np.asarray(wire['route'], dtype=np.int32).reshape(-1, 1, 2)
        cv2.polylines(overlay, [points], False, (255, 110, 0), width * 3, cv2.LINE_AA)
    canvas = cv2.addWeighted(overlay, 0.35, canvas, 0.65, 0)
    for node in nodes:
        x, y, w, h = (int(v) for v in node['bbox'])
        cv2.rectangle(canvas, (x, y), (x + w, y + h), (0, 165, 0), width, cv2.LINE_AA)
        center = centers[node['id']]
        cv2.circle(canvas, center, width * 2, (230, 50, 170), -1, cv2.LINE_AA)
        cv2.putText(canvas, f"{node['id']}:{node['shape']}", (x, max(18, y - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 190), 2, cv2.LINE_AA)
    return canvas


def draw_direction_hypotheses(image, nodes, graph, edges):
    """Mark visual and inferred flow directions on the routed graph preview."""
    canvas = draw_connections(image, nodes, graph)
    centers = {node['id']: tuple(int(v) for v in node['center']) for node in nodes}
    for edge in edges:
        if 'flow_from' not in edge:
            if edge.get('flow_basis') == 'conflict':
                a,b = centers[edge['from']],centers[edge['to']]
                middle = tuple(np.rint((np.asarray(a)+b)/2).astype(int))
                cv2.putText(canvas,'!',middle,cv2.FONT_HERSHEY_SIMPLEX,
                            .8,(0,0,255),2,cv2.LINE_AA)
            continue
        source, target = edge['flow_from'], edge['flow_to']
        route = edge.get('route')
        if route:
            points = [tuple(map(int,point)) for point in route]
            if source != edge['from']:
                points.reverse()
        else:
            points = [centers[source],centers[target]]
        segments = [(np.linalg.norm(np.subtract(b,a)),a,b)
                    for a,b in zip(points,points[1:])]
        length,a,b = max(segments,key=lambda item:item[0])
        if length < (8 if route else 15):
            continue
        direction = (np.asarray(b,dtype=float)-a)/length
        middle = (np.asarray(a,dtype=float)+b)/2
        half_arrow = min(14, length*.4) if route else 14
        start = tuple(np.rint(middle-direction*half_arrow).astype(int))
        end = tuple(np.rint(middle+direction*half_arrow).astype(int))
        color = (0,150,0) if edge.get('flow_basis') == 'arrowhead' else (0,120,255)
        cv2.arrowedLine(canvas,start,end,color,3,cv2.LINE_AA,tipLength=.45)
    footer = np.full((52,canvas.shape[1],3),255,np.uint8)
    cv2.putText(footer,'Green: visible arrow', (8,14),cv2.FONT_HERSHEY_SIMPLEX,
                .38,(0,130,0),1,cv2.LINE_AA)
    cv2.putText(footer,'Orange: inferred flow', (8,30),cv2.FONT_HERSHEY_SIMPLEX,
                .38,(0,100,210),1,cv2.LINE_AA)
    cv2.putText(footer,'Red !: conflicting directions', (8,46),cv2.FONT_HERSHEY_SIMPLEX,
                .38,(0,0,210),1,cv2.LINE_AA)
    return np.vstack((canvas,footer))
