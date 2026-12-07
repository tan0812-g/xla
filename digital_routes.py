"""Trace orthogonal connectors on small digital diagrams."""
import cv2
import numpy as np


def trace_digital_routes(image, nodes, graph, edges):
    """Attach paths only when each segment follows visible ink outside the symbols."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    distance = cv2.distanceTransform(np.uint8(gray >= 225), cv2.DIST_L2, 3)
    by_id = {node['id']: node for node in nodes}
    columns = {node['center'][0] for node in nodes}
    rows = {node['center'][1] for node in nodes}

    def ports(node):
        x, y, w, h = node['bbox']
        cx, cy = node['center']
        return [((x, cy), (-1, 0)), ((x+w, cy), (1, 0)),
                ((cx, y), (0, -1)), ((cx, y+h), (0, 1))]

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

    for edge in edges:
        if edge.get('route'):
            continue
        a, b = edge['from'], edge['to']
        boxes = [node['bbox'] for node in nodes if node['id'] not in (a, b)]
        best = None
        for start, start_dir in ports(by_id[a]):
            for end, end_dir in ports(by_id[b]):
                for points in routes(start, end, start_dir, end_dir):
                    if (np.dot(np.subtract(points[1], start), start_dir) <= 0 or
                            np.dot(np.subtract(points[-2], end), end_dir) <= 0):
                        continue
                    cost = score(points, boxes)
                    if cost is not None and (best is None or cost < best[0]):
                        best = cost, points
        if best is not None:
            edge['route'] = [list(point) for point in best[1]]
            edge['detection'] = 'digital_ink_route'
            graph.edges[a, b].update(route=edge['route'], detection=edge['detection'])
