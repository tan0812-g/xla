"""Extract symbols and shared connectors from digital diagrams with filled boxes."""
from collections import deque

import cv2
import networkx as nx
import numpy as np


def _stroke_route(component, start, end):
    """Find a pixel path and simplify it for the overlay."""
    parents = {start: None}
    queue = deque([start])
    height, width = component.shape
    while queue:
        x, y = current = queue.popleft()
        if current == end:
            break
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1),
                       (-1, -1), (-1, 1), (1, -1), (1, 1)):
            next_x, next_y = point = x+dx, y+dy
            if (0 <= next_x < width and 0 <= next_y < height
                    and component[next_y, next_x] and point not in parents):
                parents[point] = current
                queue.append(point)
    path = []
    point = end
    while point is not None:
        path.append(point)
        point = parents[point]
    return cv2.approxPolyDP(np.asarray(path[::-1], np.int32), 1.8, False).reshape(-1, 2).tolist()


def extract_filled_diagram(image):
    """Use filled symbols as ports, following each connected dark stroke."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    if np.mean(gray >= 245) < .55:
        return None
    fill = np.uint8((hsv[:, :, 1] >= 55) & (hsv[:, :, 2] >= 160))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(fill, 8)
    candidates = []
    for index, (x, y, width, height, area) in enumerate(stats[1:], 1):
        if area < gray.size*.006 or min(width, height) < 20:
            continue
        local = np.uint8(labels[y:y+height, x:x+width] == index)
        contours, _ = cv2.findContours(local, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contour = max(contours, key=cv2.contourArea)
        polygon = cv2.approxPolyDP(contour, .025*cv2.arcLength(contour, True), True)
        solidity = area / (width*height)
        if len(polygon) == 4 and solidity >= .83:
            shape = 'rectangle'
        elif len(polygon) == 4 and .40 <= solidity <= .63:
            shape = 'diamond'
        elif len(polygon) >= 6 and .64 <= solidity <= .88:
            shape = 'oval'
        else:
            continue
        box = [int(v) for v in (x, y, width, height)]
        center = [int(x+width//2), int(y+height//2)]
        candidates.append((index, dict(shape=shape, bbox=box, center=center, area=float(area))))
    if not 3 <= len(candidates) <= 24 or sum(n['area'] for _, n in candidates) < gray.size*.04:
        return None
    candidates.sort(key=lambda item: (item[1]['center'][1], item[1]['center'][0]))
    nodes = []
    graph = nx.Graph()
    neighborhoods = []
    for node_id, (label, node) in enumerate(candidates):
        node['id'] = node_id
        nodes.append(node)
        graph.add_node(node_id, shape=node['shape'], center=node['center'])
        neighborhoods.append(cv2.dilate(np.uint8(labels == label), np.ones((13, 13), np.uint8)) > 0)

    ink = np.uint8((gray < 190) & (cv2.dilate(fill, np.ones((7, 7), np.uint8)) == 0))
    _, strokes, stats, _ = cv2.connectedComponentsWithStats(ink, 8)
    segments = []
    for label, stat in enumerate(stats[1:], 1):
        if stat[4] < 20:
            continue
        component = strokes == label
        ports = []
        for node, neighborhood in zip(nodes, neighborhoods):
            ys, xs = np.where(component & neighborhood)
            if not len(xs):
                continue
            cx, cy = node['center']
            index = int(np.argmin((xs-cx)**2 + (ys-cy)**2))
            port = int(xs[index]), int(ys[index])
            vertical = abs(port[1]-cy) > abs(port[0]-cx)
            spread = np.ptp(xs if vertical else ys)
            ports.append((node['id'], port, spread >= 3))
        if len(ports) >= 2:
            segments.append((label, ports))

    edges = []

    def add_edge(source, target, route, visible):
        if source == target or graph.has_edge(source, target):
            return
        graph.add_edge(source, target, route=route, detection='filled_box_stroke')
        edges.append({'from': source, 'to': target, 'route': route,
                      'direction': 'arrowhead' if visible else 'unknown',
                      'flow_from': source, 'flow_to': target,
                      'flow_basis': 'arrowhead' if visible else 'graph_topology'})

    direct_segments = {}
    shared_segments = []
    for label, ports in segments:
        ends = [port for port in ports if port[2]]
        sources = [port for port in ports if not port[2]]
        if len(ends) != 1 or not sources:
            continue
        target, end, _ = ends[0]
        component = strokes == label
        for source, start, _ in sources:
            add_edge(source, target, _stroke_route(component, start, end), len(ports) == 2)
        if len(ports) == 2:
            direct_segments[label] = target
        else:
            shared_segments.append((label, sources, target))

    # A visible arrow ending just short of a vertical wire can feed the
    # downstream symbol of that wire. Project the shared branch to it.
    for label, sources, downstream in shared_segments:
        component = strokes == label
        feedback = []
        # Consider gaps at the level of a receiving wire, including a tip
        # in the middle of the component's bounding box.
        receiving_rows = np.unique(np.where(np.isin(strokes, list(direct_segments)))[0])
        for y in receiving_rows:
            if not 3 <= y < gray.shape[0]-3:
                continue
            run_boundaries = np.diff(np.pad(component[y].astype(np.int8), 1))
            tips = [(int(x), -1) for x in np.flatnonzero(run_boundaries == 1)]
            tips += [(int(x)-1, 1) for x in np.flatnonzero(run_boundaries == -1)]
            for extreme, direction in tips:
                inside = extreme - direction*5
                if not 0 <= inside < gray.shape[1]:
                    continue
                if not (component[y-3:y, inside].any() and component[y+1:y+4, inside].any()):
                    continue
                if not component[y, min(extreme, inside):max(extreme, inside)+1].all():
                    continue
                for gap in range(1, 13):
                    x = extreme + direction*gap
                    if not 0 <= x < gray.shape[1]:
                        break
                    other = int(strokes[y, x])
                    if other not in direct_segments:
                        continue
                    if y < 4 or y+4 >= gray.shape[0] or np.count_nonzero(strokes[y-4:y+5, x] == other) < 7:
                        continue
                    target = direct_segments[other]
                    if target != downstream and target not in {source for source, _, _ in sources}:
                        feedback.append((target, (extreme, int(y))))
                    break
        if len({target for target, _ in feedback}) == 1:
            target, tip = feedback[0]
            for source, start, _ in sources:
                add_edge(source, target, _stroke_route(component, start, tip), False)

    if not edges or not nx.is_connected(graph):
        return None
    return ink*255, nodes, graph, edges
