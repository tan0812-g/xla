"""Trace connectors on digital diagrams."""
import cv2
import networkx as nx
import numpy as np


def mark_rounded_boxes(image, nodes, graph):
    """Record rounded corners while preserving the rectangle shape label."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    for node in nodes:
        if node['shape'] != 'rectangle':
            continue
        x, y, width, height = node['bbox']
        if min(width, height) < 32:
            continue
        box = gray[y:y+height, x:x+width]
        corners = (box, box[::-1], box[:, ::-1], box[::-1, ::-1])
        # Require a pale corner, an inked curve just inside it, and ink
        # continuing along both sides of the curve.
        if all(corner[:3, :3].min() >= 215 and corner[:5, :5].min() < 160
               and corner[:3, 5:16].min() < 160 and corner[5:16, :3].min() < 160
               for corner in corners):
            node['outline'] = 'rounded_rectangle'
            graph.nodes[node['id']]['outline'] = node['outline']


def trace_digital_routes(image, nodes, graph, edges):
    """Attach paths only when each segment follows visible ink outside the symbols."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    distance = cv2.distanceTransform(np.uint8(gray >= 225), cv2.DIST_L2, 3)
    by_id = {node['id']: node for node in nodes}
    columns = {node['center'][0] for node in nodes}
    rows = {node['center'][1] for node in nodes}

    def ports(node, off_center=False):
        x, y, w, h = node['bbox']
        cx, cy = node['center']
        result = [((x, cy), (-1, 0)), ((x+w, cy), (1, 0)),
                  ((cx, y), (0, -1)), ((cx, y+h), (0, 1))]
        if off_center and node['shape'] == 'rectangle':
            for offset in (-w//3, w//3):
                result.extend([((cx+offset, y), (0, -1)), ((cx+offset, y+h), (0, 1))])
        return result

    def routes(start, end, start_dir, end_dir):
        if abs(start_dir[0]) != abs(end_dir[0]):
            bend = (end[0], start[1]) if start_dir[0] else (start[0], end[1])
            yield [start, bend, end]
        elif start_dir[0]:
            if abs(start[1]-end[1]) <= 2:
                yield [start, end]
            for x in sorted(columns | {(start[0]+end[0])//2}):
                yield [start, (x, start[1]), (x, end[1]), end]
        else:
            if abs(start[0]-end[0]) <= 2:
                yield [start, end]
            for y in sorted(rows | {(start[1]+end[1])//2}):
                yield [start, (start[0], y), (end[0], y), end]

    def score(points, boxes):
        cost = 0
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            length = max(abs(x2-x1), abs(y2-y1))
            if length < 3:
                return None
            xs = np.rint(np.linspace(x1, x2, length+1)).astype(int)
            ys = np.rint(np.linspace(y1, y2, length+1)).astype(int)
            if (xs.min() < 0 or ys.min() < 0 or
                    xs.max() >= gray.shape[1] or ys.max() >= gray.shape[0]):
                return None
            if any(np.any((xs > x+1) & (xs < x+w-1) & (ys > y+1) & (ys < y+h-1))
                   for x, y, w, h in boxes):
                return None
            gaps = int(np.count_nonzero(distance[ys, xs] > 2))
            if gaps > max(2, length*.07):
                return None
            cost += length + 4*gaps + 3
        return cost

    def find_route(a, b, boxes, off_center=False):
        best = None
        for start, start_dir in ports(by_id[a], off_center):
            for end, end_dir in ports(by_id[b], off_center):
                for points in routes(start, end, start_dir, end_dir):
                    if (np.dot(np.subtract(points[1], start), start_dir) <= 0 or
                            np.dot(np.subtract(points[-2], end), end_dir) <= 0):
                        continue
                    cost = score(points, boxes)
                    if cost is not None and (best is None or cost < best[0]):
                        best = cost, points
        return best

    def has_head(port, previous):
        direction = np.subtract(previous, port).astype(float)
        direction /= np.linalg.norm(direction)
        perpendicular = np.array([-direction[1], direction[0]])
        for side in (-1, 1):
            samples = np.rint(port + np.arange(3, 10)[:, None]*direction
                              + side*2*perpendicular).astype(int)
            xs, ys = samples.T
            if (xs.min() < 0 or ys.min() < 0 or xs.max() >= gray.shape[1]
                    or ys.max() >= gray.shape[0] or np.count_nonzero(gray[ys, xs] < 225) < 2):
                return False
        return True

    for edge in edges:
        if edge.get('route'):
            continue
        a, b = edge['from'], edge['to']
        boxes = [node['bbox'] for node in nodes if node['id'] not in (a, b)]
        best = find_route(a, b, boxes)
        # Off-center ports are common on loop wires that enter through a corner.
        if best is None and {by_id[a]['shape'], by_id[b]['shape']} == {'rectangle', 'diamond'}:
            best = find_route(a, b, boxes, off_center=True)
        if best is not None:
            route = best[1]
            edge['route'] = [list(point) for point in route]
            edge['detection'] = 'digital_ink_route'
            if len(route) > 2:
                at_a = has_head(route[0], route[1])
                at_b = has_head(route[-1], route[-2])
                if at_a != at_b:
                    edge['routed_arrow'] = [b, a] if at_a else [a, b]
            graph.edges[a, b].update(route=edge['route'], detection=edge['detection'])


def trace_straight_arrows(image, nodes):
    """Find straight wires with visible arrowheads across gaps left by labels."""
    graph = nx.Graph()
    graph.add_nodes_from((node['id'], {'center': node['center'], 'shape': node['shape']})
                         for node in nodes)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape
    mask = np.zeros(gray.shape, np.int32)
    for index, node in enumerate(nodes, 1):
        x, y, w, h = node['bbox']
        cx, cy = node['center']
        if node['shape'] == 'diamond':
            points = np.array([(x, cy), (cx, y), (x+w-1, cy), (cx, y+h-1)])
            cv2.fillConvexPoly(mask, points, index)
        elif node['shape'] == 'oval':
            cv2.ellipse(mask, (cx, cy), (w//2, h//2), 0, 0, 360, index, -1)
        else:
            cv2.rectangle(mask, (x, y), (x+w-1, y+h-1), index, -1)

    ink = np.uint8((gray < 195) & (mask == 0))
    distance = cv2.distanceTransform(1-ink, cv2.DIST_L2, 3)
    segments = cv2.HoughLinesP(ink*255, 1, np.pi/360, 10, minLineLength=12, maxLineGap=3)
    if segments is None:
        return graph, []
    steps = np.arange(1, max(height, width))[:, None]
    head_depths = np.arange(3, 9)[:, None]

    def in_image(points):
        x, y = points.T
        return (x >= 0) & (x < width) & (y >= 0) & (y < height)

    def find_port(origin, direction):
        points = np.rint(origin + steps*direction).astype(int)
        points = points[in_image(points)]
        x, y = points.T
        hits = np.flatnonzero(mask[y, x])
        if not len(hits) or hits[0] == 0:
            return None
        stop = hits[0]
        port = points[stop]
        perpendicular = np.array([-direction[1], direction[0]])
        wings = []
        for side in (-1, 1):
            wing = np.rint(port - head_depths*direction + side*perpendicular*1.8).astype(int)
            wx, wy = wing[in_image(wing)].T
            wings.append(int(ink[wy, wx].sum()))
        node_id = nodes[mask[y[stop], x[stop]]-1]['id']
        return node_id, port, distance[y[:stop], x[:stop]], min(wings)

    arrows = {}
    for x, y, end_x, end_y in segments.reshape(-1, 4):
        direction = np.array([end_x-x, end_y-y], dtype=float)
        direction /= np.linalg.norm(direction)
        origin = np.array([(x+end_x)/2, (y+end_y)/2])
        first, second = find_port(origin, -direction), find_port(origin, direction)
        if first is None or second is None or first[0] == second[0]:
            continue
        coverage = float(np.mean(np.concatenate((first[2], second[2])) < 1.6))
        strongest_head = max(first[3], second[3])
        if coverage < .8 or strongest_head < 3 or abs(first[3] - second[3]) < 2:
            continue
        source, target = (first, second) if second[3] > first[3] else (second, first)
        pair = source[0], target[0]
        score = coverage, target[3]
        if pair not in arrows or score > arrows[pair][0]:
            arrows[pair] = score, [source[1].tolist(), target[1].tolist()]

    edges = []
    return_wires = []
    ranked_arrows = sorted(arrows.items(), key=lambda entry: entry[1][0], reverse=True)
    for (source, target), (_, route) in ranked_arrows:
        if graph.has_edge(source, target):
            # Two arrows must have separate ports; nearby Hough lines can
            # otherwise report opposite directions on the very same stroke.
            previous = graph.edges[source, target]['route']
            if min(np.linalg.norm(np.subtract(a, b)) for a in route for b in previous) <= 10:
                continue
            return_wires.append({'from': source, 'to': target, 'route': route,
                                 'flow_basis': 'arrowhead', 'detection': 'digital_straight_arrow'})
            continue
        graph.add_edge(source, target, route=route, detection='digital_straight_arrow')
        edges.append({'from': source, 'to': target, 'route': route, 'direction': 'arrowhead',
                      'flow_from': source, 'flow_to': target, 'flow_basis': 'arrowhead',
                      'detection': 'digital_straight_arrow'})
    graph.graph['return_wires'] = return_wires
    return graph, edges
