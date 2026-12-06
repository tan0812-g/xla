"""Experimental geometric proposals for sketches whose symbol borders are open."""

import cv2
import networkx as nx
import numpy as np


def _outline(shape, width, height):
    template = np.zeros((height, width), np.uint8)
    if shape == 'oval':
        cv2.ellipse(template, (width // 2, height // 2),
                    (width // 2 - 3, height // 2 - 3), 0, 0, 360, 1, 1)
    else:
        if shape == 'rectangle':
            points = [[2, 2], [width-3, 2], [width-3, height-3], [2, height-3]]
        elif shape == 'diamond':
            points = [[width//2, 2], [width-3, height//2],
                      [width//2, height-3], [2, height//2]]
        else:
            points = [[width//5, 2], [width-3, 2],
                      [width-width//5-2, height-3], [2, height-3]]
        cv2.polylines(template, [np.asarray(points, np.int32)], True, 1, 1)
    return template


def detect_open_stroke_nodes(binary):
    """Find likely symbols by outline agreement, even when contours do not close.

    This is a proposal method for small, high-contrast sketches. Its threshold
    is intentionally strict; callers should report uncertain shape types.
    """
    height, width = binary.shape
    scale = 480 / max(height, width)
    work = cv2.resize(binary, (round(width*scale), round(height*scale)),
                      interpolation=cv2.INTER_NEAREST) if abs(scale-1) > .05 else binary
    ink = cv2.dilate(work, np.ones((5, 5), np.uint8)).astype(np.float32) / 255
    candidates = []
    for shape in ('oval', 'rectangle', 'diamond', 'parallelogram'):
        for box_width in range(50, 191, 10):
            for box_height in range(25, 111 if shape == 'diamond' else 76, 5):
                if box_width >= ink.shape[1]*.48 or box_height >= ink.shape[0]*.28:
                    continue
                if shape == 'parallelogram' and box_width / box_height < 1.5:
                    continue
                template = _outline(shape, box_width, box_height)
                response = cv2.matchTemplate(ink, template.astype(np.float32),
                                             cv2.TM_CCORR) / np.count_nonzero(template)
                for _ in range(3):
                    _, raw, _, (x, y) = cv2.minMaxLoc(response)
                    score = float(raw) * ((box_width+box_height)/160)**.18
                    if score < .85:
                        break
                    candidates.append((score, shape, x, y, box_width, box_height))
                    cv2.rectangle(response,
                                  (max(0, x-box_width//4), max(0, y-box_height//4)),
                                  (min(response.shape[1]-1, x+box_width//4),
                                   min(response.shape[0]-1, y+box_height//4)), 0, -1)
    selected = []
    for item in sorted(candidates, reverse=True):
        _, _, x, y, w, h = item
        if item[0] < .89:
            break
        if any(abs(x+w/2-(ox+ow/2)) < max(w, ow)*.4 and
               abs(y+h/2-(oy+oh/2)) < max(h, oh)*.8
               for _, _, ox, oy, ow, oh in selected):
            continue
        selected.append(item)
        if len(selected) >= 40:
            break
    revised = []
    for score, shape, x, y, w, h in selected:
        original_shape = shape
        nearby = [item for item in candidates
                  if item[0] >= score-.025 and
                  abs(item[2]+item[4]/2-(x+w/2)) < w*.3 and
                  abs(item[3]+item[5]/2-(y+h/2)) < max(h, item[5])*.9]
        if shape == 'diamond' and w/h > 2.1:
            alternatives = [item for item in nearby if item[1] == 'oval']
            if alternatives:
                score, shape, x, y, w, h = max(alternatives)
        elif shape == 'oval' and w/h > 3:
            alternatives = [item for item in nearby if item[1] == 'rectangle']
            if alternatives:
                above = [item for item in selected
                         if item[3]+item[5]/2 < y and
                         abs(item[2]+item[4]/2-(x+w/2)) < w/2]
                below = [item for item in selected
                         if item[3]+item[5]/2 > y+h and
                         abs(item[2]+item[4]/2-(x+w/2)) < w/2]
                target = None
                if above and below:
                    upper = max(above, key=lambda item: item[3]+item[5]/2)
                    lower = min(below, key=lambda item: item[3]+item[5]/2)
                    target = (upper[2]+upper[4]/2+lower[2]+lower[4]/2)/2
                score, shape, x, y, w, h = max(
                    alternatives,
                    key=lambda item: item[0] - (.001*abs(item[2]+item[4]/2-target)
                                               if target is not None else 0))
        elif shape == 'rectangle' and w/h > 2.5:
            alternatives = [item for item in nearby if item[1] == 'parallelogram']
            if alternatives:
                shape = 'parallelogram'
        revised.append((score, shape, x, y, w, h, original_shape))
    nodes = []
    factor = max(height, width) / max(work.shape)
    for score, shape, x, y, w, h, original_shape in revised:
        bx, by, bw, bh = [round(v*factor) for v in (x, y, w, h)]
        cx, cy = bx+bw//2, by+bh//2
        if shape == 'parallelogram' and original_shape == 'parallelogram':
            votes = sorted((item for item in candidates
                            if item[1] == shape and item[0] >= score-.06 and
                            abs(item[2]+item[4]/2-(x+w/2)) < w*.28 and
                            abs(item[3]+item[5]/2-(y+h/2)) < h*.65), reverse=True)[:25]
            if len(votes) >= 5:
                cx = round(np.mean([item[2]+item[4]/2 for item in votes])*factor)
                cy = round(np.mean([item[3]+item[5]/2 for item in votes])*factor)
        nodes.append(dict(id=0, shape=shape, bbox=[bx, by, bw, bh],
                          center=[cx, cy], area=float(bw*bh),
                          outline_score=round(score, 3)))
    nodes.sort(key=lambda node: (node['center'][1], node['center'][0]))
    for index, node in enumerate(nodes):
        node['id'] = index
    return nodes


def refine_open_ellipses(nodes, binary):
    """Replace a text-sized box proposal with its enclosing closed ellipse."""
    contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    ellipses = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if w < 80 or h < 30 or w/h < 2.4:
            continue
        fill = cv2.contourArea(contour)/max(1,w*h)
        if .70 <= fill <= .84:
            ellipses.append((x,y,w,h))
    refined = [dict(node) for node in nodes]
    for node in refined:
        if node['shape'] not in ('rectangle','parallelogram'):
            continue
        cx, cy = node['center']
        nw = node['bbox'][2]
        choices = [(w*h,x,y,w,h) for x,y,w,h in ellipses
                   if x+w*.15 <= cx <= x+w*.85 and
                   y+h*.15 <= cy <= y+h*.85 and
                   .4*w <= nw <= .85*w]
        if not choices:
            continue
        _, x, y, w, h = min(choices)
        node.update(shape='oval',bbox=[x,y,w,h],center=[x+w//2,y+h//2],
                    area=float(w*h),source='enclosing_ellipse')
    return refined


def refine_blue_ink_nodes(nodes, binary):
    """Remove weak grid proposals and recover straight boxes from pen strokes."""
    candidates = [node for node in nodes if node.get('outline_score', 0) >= .9]
    kept = []
    for node in candidates:
        x, y, w, h = node['bbox']
        covers = 0
        for other in candidates:
            if other is node or node['area'] <= other['area']*1.5:
                continue
            ox, oy, ow, oh = other['bbox']
            overlap = max(0, min(x+w, ox+ow)-max(x, ox))*max(0, min(y+h, oy+oh)-max(y, oy))
            if overlap/max(1, ow*oh) > .25:
                covers += 1
        if covers < 2:
            kept.append(dict(node))
    for node in kept:
        if node['shape'] != 'parallelogram':
            continue
        x, y, w, h = node['bbox']
        lines = cv2.HoughLinesP(binary[y:y+h, x:x+w], 1, np.pi/180,
                                threshold=15, minLineLength=max(15, round(min(w,h)*.3)),
                                maxLineGap=5)
        if lines is None:
            continue
        horizontal = vertical = 0.0
        for x1, y1, x2, y2 in lines.reshape(-1, 4):
            if abs(y2-y1) <= max(4, h*.1):
                horizontal = max(horizontal, abs(x2-x1)/w)
            if abs(x2-x1) <= max(4, w*.05) and (x1 < w*.15 or x1 > w*.85):
                vertical = max(vertical, abs(y2-y1)/h)
        if horizontal > .65 and vertical > .6:
            node['shape'] = 'rectangle'
    kept.sort(key=lambda node: (node['center'][1], node['center'][0]))
    for index, node in enumerate(kept):
        node['id'] = index
    return kept


def _vertical_pair_rectangles(binary, bounds):
    """Propose open rectangles from two aligned, nearly vertical sides."""
    x1, y1, x2, y2 = bounds
    scale = min(binary.shape)/1540
    lines = cv2.HoughLinesP(binary[y1:y2, x1:x2], 1, np.pi/180,
                            threshold=max(12, round(20*scale)),
                            minLineLength=max(15, round(25*scale)),
                            maxLineGap=max(8, round(15*scale)))
    if lines is None:
        return []
    segments = []
    for left, top, right, bottom in lines.reshape(-1, 4):
        dx, dy = abs(int(right)-int(left)), abs(int(bottom)-int(top))
        if dy >= 25*scale and dx/dy < .2:
            segments.append((round((int(left)+int(right))/2)+x1,
                             min(int(top), int(bottom))+y1,
                             max(int(top), int(bottom))+y1))
    clusters = []
    for x, top, bottom in sorted(segments):
        matches = [i for i, item in enumerate(clusters)
                   if abs(x-item[0]) <= 7*scale and
                   top <= item[2]+22*scale and bottom >= item[1]-22*scale]
        if not matches:
            clusters.append([x, top, bottom, 1])
            continue
        item = clusters[matches[0]]
        item[0] = round((item[0]*item[3]+x)/(item[3]+1))
        item[1], item[2], item[3] = min(item[1], top), max(item[2], bottom), item[3]+1
        for index in reversed(matches[1:]):
            other = clusters.pop(index)
            item[0] = round((item[0]*item[3]+other[0]*other[3])/(item[3]+other[3]))
            item[1], item[2], item[3] = (min(item[1], other[1]),
                                          max(item[2], other[2]), item[3]+other[3])
    clusters = sorted((c for c in clusters if c[2]-c[1] >= 50*scale),
                      key=lambda c: c[0])
    proposals = []
    for index, first in enumerate(clusters):
        for second in clusters[index+1:]:
            left, top_left, bottom_left, _ = first
            right, top_right, bottom_right, _ = second
            width = right-left
            if width > 220*scale:
                break
            if width < 75*scale:
                continue
            overlap = min(bottom_left, bottom_right)-max(top_left, top_right)
            if (overlap < max(35*scale, .5*min(bottom_left-top_left,
                                             bottom_right-top_right)) or
                    abs(top_left-top_right) > 55*scale or
                    abs(bottom_left-bottom_right) > 65*scale):
                continue
            top, bottom = min(top_left, top_right), max(bottom_left, bottom_right)
            height = bottom-top
            if not 55*scale <= height <= 170*scale:
                continue
            inner = binary[:, left+round(10*scale):right-round(10*scale)]
            top_support = float(np.mean(inner[max(0, top-round(7*scale)):top+round(8*scale)] > 0))
            bottom_support = float(np.mean(inner[max(0, bottom-round(7*scale)):bottom+round(8*scale)] > 0))
            if top_support+bottom_support < .1:
                continue
            quality = ((bottom_left-top_left)+(bottom_right-top_right))/(2*height)
            if quality < .73:
                continue
            proposals.append((quality, [left, top, width, height]))
    return sorted(proposals, reverse=True)


def supplement_open_rectangles(binary, nodes):
    """Add conservative rectangle proposals around an existing diagram.

    The closed-contour detector supplies the diagram bounds. Searching its
    neighborhood keeps the template scale useful on a large phone page.
    """
    anchors = [n for n in nodes if n['shape'] not in ('start', 'end')]
    if len(anchors) < 3:
        return nodes
    height, width = binary.shape
    left = min(n['bbox'][0] for n in anchors)
    right = max(n['bbox'][0]+n['bbox'][2] for n in anchors)
    top = min(n['bbox'][1] for n in anchors)
    bottom = max(n['bbox'][1]+n['bbox'][3] for n in anchors)
    span_x, span_y = right-left, bottom-top
    x1 = max(0, round(left-.12*span_x))
    x2 = min(width, round(right+.12*span_x))
    y1 = max(0, round(top-.10*span_y))
    y2 = min(height, round(bottom+.18*span_y))
    if min(x2-x1, y2-y1) < 200:
        return nodes
    proposals = detect_open_stroke_nodes(binary[y1:y2, x1:x2])
    large_page = min(height, width) >= 900
    merged = [dict(node) for node in nodes
              if not (large_page and node['shape'] == 'start' and
                      max(node['bbox'][2:]) < min(height, width)*.01 and
                      node['center'][1] < y1)]
    for proposal in proposals:
        x, y, w, h = proposal['bbox']
        x += x1
        y += y1
        cx, cy = proposal['center']
        cx += x1
        cy += y1
        if (proposal['shape'] != 'rectangle' or w/max(h, 1) > 3 or
                w > width*.25 or proposal['outline_score'] < .89 or
                (large_page and x+w >= width-5 and x > width*.7)):
            continue
        if any((max(0, min(x+w, ox+ow)-max(x, ox)) *
                max(0, min(y+h, oy+oh)-max(y, oy))) / min(w*h, ow*oh) > .3
               for ox, oy, ow, oh in (n['bbox'] for n in merged)):
            continue
        if any(np.hypot(cx-n['center'][0], cy-n['center'][1]) < min(height, width)*.04
               for n in merged):
            continue
        merged.append(dict(proposal, bbox=[x, y, w, h], center=[cx, cy]))
    if large_page:
        for quality, (x, y, w, h) in _vertical_pair_rectangles(binary, (x1, y1, x2, y2)):
            cx, cy = x+w//2, y+h//2
            overlaps = []
            for index, node in enumerate(merged):
                ox, oy, ow, oh = node['bbox']
                overlap = max(0, min(x+w, ox+ow)-max(x, ox)) * max(0, min(y+h, oy+oh)-max(y, oy))
                if overlap/min(w*h, ow*oh) > .35:
                    overlaps.append(index)
            if overlaps:
                if len(overlaps) == 1:
                    node = merged[overlaps[0]]
                    if (node['shape'] == 'rectangle' and node['bbox'][3] < h*.7 and
                            abs(node['center'][0]-cx) < w*.3):
                        merged[overlaps[0]] = dict(id=0, shape='rectangle',
                                                   bbox=[x, y, w, h], center=[cx, cy],
                                                   area=float(w*h), source='vertical_pair')
                continue
            if any(np.hypot(cx-n['center'][0], cy-n['center'][1]) < min(height, width)*.035
                   for n in merged):
                continue
            merged.append(dict(id=0, shape='rectangle', bbox=[x, y, w, h],
                               center=[cx, cy], area=float(w*h),
                               source='vertical_pair'))
    merged.sort(key=lambda n: (n['center'][1], n['center'][0]))
    for index, node in enumerate(merged):
        node['id'] = index
    return merged


def refine_handdrawn_edges(image, nodes, graph):
    """Check orthogonal wires on a large sketch using darker pen strokes.

    Ruled paper can join nearby symbols through one connected component.
    Remove unsupported diagonal rectangle links, then recover vertical wires
    and dashed horizontal wires from line segments in the open gaps.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    side = min(gray.shape)
    if side < 900 or len(nodes) < 3:
        return graph
    result = graph.copy()
    by_id = {node['id']: node for node in nodes}
    scale = side/1540
    threshold = float(np.clip(np.quantile(gray, .035), 170, 210))
    pen = np.uint8(gray < threshold)*255
    lines = cv2.HoughLinesP(pen, 1, np.pi/180,
                            threshold=max(8, round(10*scale)),
                            minLineLength=max(10, round(12*scale)),
                            maxLineGap=max(6, round(8*scale)))
    segments = [tuple(map(int, line)) for line in lines.reshape(-1, 4)] if lines is not None else []
    for a, b in list(result.edges()):
        first, second = by_id[a], by_id[b]
        dx = abs(first['center'][0]-second['center'][0])
        dy = abs(first['center'][1]-second['center'][1])
        if (first['shape'] == second['shape'] == 'rectangle' and
                dx > side*.08 and dy > side*.035):
            result.remove_edge(a, b)

    def unobstructed(a, b, axis, low, high, cross):
        for node in nodes:
            if node['id'] in (a, b):
                continue
            x, y, w, h = node['bbox']
            if axis == 'x' and x < high and x+w > low and y-15*scale <= cross <= y+h+15*scale:
                return False
            if axis == 'y' and y < high and y+h > low and x-15*scale <= cross <= x+w+15*scale:
                return False
        return True

    for index, first in enumerate(nodes):
        for second in nodes[index+1:]:
            a, b = first['id'], second['id']
            if result.has_edge(a, b):
                continue
            fx, fy, fw, fh = first['bbox']
            sx, sy, sw, sh = second['bbox']
            dx = abs(first['center'][0]-second['center'][0])
            dy = abs(first['center'][1]-second['center'][1])
            if dx < side*.09:
                upper, lower = (first, second) if fy < sy else (second, first)
                ux, uy, uw, uh = upper['bbox']
                lx, ly, lw, lh = lower['bbox']
                low, high = uy+uh, ly
                gap = high-low
                left, right = max(ux, lx)+round(10*scale), min(ux+uw, lx+lw)-round(10*scale)
                if (20*scale <= gap <= side*.25 and right > left+10*scale and
                        unobstructed(a, b, 'y', low, high, (left+right)/2)):
                    for x1, y1, x2, y2 in segments:
                        sx_delta, sy_delta = abs(x2-x1), abs(y2-y1)
                        overlap = max(0, min(max(y1, y2), high)-max(min(y1, y2), low))
                        if (sy_delta >= 20*scale and sx_delta/sy_delta < .2 and
                                left <= min(x1, x2) <= right and
                                overlap >= max(20*scale, gap*.3)):
                            result.add_edge(a, b)
                            break
            if result.has_edge(a, b) or dy > min(dx*.1, side*.05):
                continue
            left_node, right_node = (first, second) if fx < sx else (second, first)
            lx, ly, lw, lh = left_node['bbox']
            rx, ry, rw, rh = right_node['bbox']
            low, high = lx+lw, rx
            gap = high-low
            cross = (left_node['center'][1]+right_node['center'][1])/2
            if (not 20*scale <= gap <= side*.25 or
                    max(ly, ry) > min(ly+lh, ry+rh) or
                    not unobstructed(a, b, 'x', low, high, cross)):
                continue
            intervals = []
            for x1, y1, x2, y2 in segments:
                length, rise = abs(x2-x1), abs(y2-y1)
                if length < 12*scale or rise/length > .2:
                    continue
                segment_low = max(low, min(x1, x2))
                segment_high = min(high, max(x1, x2))
                if segment_high <= segment_low:
                    continue
                center_x = (segment_low+segment_high)/2
                expected_y = (left_node['center'][1] +
                              (right_node['center'][1]-left_node['center'][1]) *
                              (center_x-left_node['center'][0]) /
                              max(1, right_node['center'][0]-left_node['center'][0]))
                if abs((y1+y2)/2-expected_y) <= 12*scale:
                    intervals.append((segment_low, segment_high))
            merged = []
            for low_x, high_x in sorted(intervals):
                if merged and low_x <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(high_x, merged[-1][1]))
                else:
                    merged.append((low_x, high_x))
            coverage = sum(high_x-low_x for low_x, high_x in merged)
            if coverage >= gap*.3 and len(merged) >= 2:
                result.add_edge(a, b)
    return result


def align_open_stroke_centers(nodes, graph):
    """Use two opposite horizontal neighbors to stabilize a box's y center."""
    by_id = {node['id']: node for node in nodes}
    for node in nodes:
        cx, cy = node['center']
        left = [by_id[other]['center'][1] for other in graph.neighbors(node['id'])
                if by_id[other]['center'][0] < cx-15 and
                abs(by_id[other]['center'][1]-cy) <= 20]
        right = [by_id[other]['center'][1] for other in graph.neighbors(node['id'])
                 if by_id[other]['center'][0] > cx+15 and
                 abs(by_id[other]['center'][1]-cy) <= 20]
        if left and right:
            node['center'][1] = round((min(left, key=lambda y: abs(y-cy))+
                                       min(right, key=lambda y: abs(y-cy)))/2)
            graph.nodes[node['id']]['center'] = node['center']


def trace_open_stroke_edges(nodes, binary, candidate_graph, *, elbow_min_support=.55):
    """Check ink between symbol boxes; allow one right-angle elbow.

    A connected component can pass near a wrong symbol. Sampling only the
    open gap makes this stricter, while also recovering a missing short wire.
    """
    distance = cv2.distanceTransform(255-binary, cv2.DIST_L2, 3)
    graph = nx.Graph()
    graph.add_nodes_from((n['id'], dict(shape=n['shape'], center=n['center'])) for n in nodes)
    by_id = {node['id']: node for node in nodes}
    lines = cv2.HoughLinesP(binary, 1, np.pi/180, threshold=12,
                            minLineLength=20, maxLineGap=12)
    diagonal_lines = []
    if lines is not None:
        for x1, y1, x2, y2 in lines.reshape(-1, 4):
            dx, dy = int(x2-x1), int(y2-y1)
            if abs(dx) > 30 and abs(dy) > 20 and .3 < abs(dy/dx) < 3:
                diagonal_lines.append((int(x1), int(y1), int(x2), int(y2)))

    def segment_score(x1, y1, x2, y2):
        length = round(max(abs(x2-x1), abs(y2-y1)))
        if length < 5:
            return 0.0
        xs = np.clip(np.rint(np.linspace(x1, x2, length)).astype(int), 0, distance.shape[1]-1)
        ys = np.clip(np.rint(np.linspace(y1, y2, length)).astype(int), 0, distance.shape[0]-1)
        return float(np.mean(distance[ys, xs] <= 2))

    def blocked(a, b, x1, y1, x2, y2):
        for node in nodes:
            if node['id'] in (a, b):
                continue
            x, y, w, h = node['bbox']
            if y1 == y2 and y-3 <= y1 <= y+h+3 and max(x1, x) <= min(x2, x+w):
                return True
            if x1 == x2 and x-3 <= x1 <= x+w+3 and max(y1, y) <= min(y2, y+h):
                return True
        return False

    def straight(a, b):
        first, second = by_id[a], by_id[b]
        x1, y1, w1, h1 = first['bbox']
        x2, y2, w2, h2 = second['bbox']
        best = 0.0
        if x1+w1 <= x2 or x2+w2 <= x1:
            left, right = (first, second) if x1 < x2 else (second, first)
            lx, ly, lw, lh = left['bbox']
            rx, ry, rw, rh = right['bbox']
            for y in range(max(ly, ry)-12, min(ly+lh, ry+rh)+13, 2):
                if 0 <= y < binary.shape[0] and not blocked(a, b, lx+lw, y, rx, y):
                    best = max(best, segment_score(lx+lw+2, y, rx-2, y))
        if y1+h1 <= y2 or y2+h2 <= y1:
            upper, lower = (first, second) if y1 < y2 else (second, first)
            ux, uy, uw, uh = upper['bbox']
            lx, ly, lw, lh = lower['bbox']
            for x in range(max(ux, lx)-12, min(ux+uw, lx+lw)+13, 2):
                if 0 <= x < binary.shape[1] and not blocked(a, b, x, uy+uh, x, ly):
                    best = max(best, segment_score(x, uy+uh+2, x, ly-2))
        return best

    def elbow(a, b):
        first, second = by_id[a], by_id[b]
        left, right = (first, second) if first['bbox'][0] < second['bbox'][0] else (second, first)
        lx, ly, lw, lh = left['bbox']
        rx, ry, rw, rh = right['bbox']
        if lx+lw >= rx or not (ly+lh < ry or ry+rh < ly):
            return 0.0
        best = 0.0
        for y in range(ly+4, ly+lh-4, 3):
            for x in range(rx+4, rx+rw-4, 3):
                end_y = ry if y < ry else ry+rh
                if (blocked(a, b, lx+lw, y, x, y) or
                        blocked(a, b, x, min(y, end_y), x, max(y, end_y))):
                    continue
                best = max(best, min(segment_score(lx+lw+2, y, x, y),
                                     segment_score(x, y, x, end_y-2 if y < ry else end_y+2)))
        # A wire can also leave the *left* side of the right-hand symbol and
        # enter the top/bottom of the left-hand symbol. The first route above
        # only covers the opposite orientation; missing this case loses a
        # branch where a decision feeds an action below and to its left.
        for y in range(ry+4, ry+rh-4, 3):
            for x in range(lx+4, lx+lw-4, 3):
                end_y = ly if y < ly else ly+lh
                if (blocked(a, b, x, y, rx, y) or
                        blocked(a, b, x, min(y, end_y), x, max(y, end_y))):
                    continue
                best = max(best, min(segment_score(x, y, rx-2, y),
                                     segment_score(x, y, x, end_y-2 if y < ly else end_y+2)))
        return best

    def diagonal(a, b):
        def near(node, px, py):
            x, y, w, h = node['bbox']
            return x-8 <= px <= x+w+8 and y-8 <= py <= y+h+8
        for x1, y1, x2, y2 in diagonal_lines:
            if ((near(by_id[a], x1, y1) and near(by_id[b], x2, y2)) or
                    (near(by_id[b], x1, y1) and near(by_id[a], x2, y2))):
                if not any(node['id'] not in (a, b) and near(node, (x1+x2)//2, (y1+y2)//2)
                           for node in nodes):
                    return True
        return False

    for i, first in enumerate(nodes):
        for second in nodes[i+1:]:
            a, b = first['id'], second['id']
            support = straight(a, b)
            if support < .55 and candidate_graph.has_edge(a, b):
                bend_support = elbow(a, b)
                if bend_support >= elbow_min_support:
                    support = max(support, bend_support)
            if support >= .55 or (candidate_graph.has_edge(a, b) and diagonal(a, b)):
                graph.add_edge(a, b)
    return graph


def trace_outer_left_returns(nodes, binary, graph):
    """Recover an outer return wire when both horizontal arms are visible.

    This deliberately handles only isolated left-hand channels. A line that
    passes through another symbol or has an ambiguous endpoint is discarded.
    """
    if len(nodes) < 3:
        return graph
    height, width = binary.shape[:2]
    lines = cv2.HoughLinesP(binary, 1, np.pi/180, threshold=18,
                            minLineLength=max(50, height//20), maxLineGap=16)
    if lines is None:
        return graph
    verticals = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        if abs(int(x1)-int(x2)) <= 10 and abs(int(y1)-int(y2)) >= height*.09:
            verticals.append(((int(x1)+int(x2))//2, min(int(y1),int(y2)),
                              max(int(y1),int(y2))))
    groups = []
    for x, lo, hi in sorted(verticals):
        matches = [group for group in groups if abs(group['x']-x) <= 5 and
                   lo <= group['hi']+20 and hi >= group['lo']-20]
        if matches:
            group = matches[0]
            group['lo'], group['hi'] = min(group['lo'],lo), max(group['hi'],hi)
            group['x'] = round((group['x']+x)/2)
        else:
            groups.append(dict(x=x,lo=lo,hi=hi))

    def arm_support(x1, x2, y):
        a, b = sorted((x1,x2))
        if b-a < 25:
            return 0.0
        row = binary[max(0,y-2):min(height,y+3),max(0,a):min(width,b)]
        return float(np.mean(np.any(row > 0, axis=0))) if row.size else 0.0

    for group in groups:
        x, lo, hi = group['x'], group['lo'], group['hi']
        if hi-lo < height*.22:
            continue
        # A return channel must lie left of all symbols at its two endpoints.
        if any(n['bbox'][0]-x < 12 and n['bbox'][1] <= hi and
               n['bbox'][1]+n['bbox'][3] >= lo for n in nodes
               if n['bbox'][0] > x):
            continue
        attachments = []
        for end in (lo, hi):
            options = []
            for node in nodes:
                nx0, ny, nw, nh = node['bbox']
                port_x = nx0+round(nw*.035) if node['shape'] == 'diamond' else nx0
                if port_x-x < 25:
                    continue
                gap = max(ny-end, end-(ny+nh), 0)
                if gap > 18:
                    continue
                for y in range(max(0,end-12),min(height,end+13),2):
                    if max(ny-y,y-(ny+nh),0) > 18:
                        continue
                    support = arm_support(x+3,port_x-2,y)
                    if support >= .72:
                        options.append((gap, -support, node['id'], y))
            options.sort()
            # Two nearby symbols at the same branch point cannot be assigned
            # reliably from the line geometry alone.
            if not options or (len({item[2] for item in options if item[0] <= options[0][0]+8}) > 1):
                break
            attachments.append((options[0][2], options[0][3]))
        if len(attachments) == 2 and attachments[0][0] != attachments[1][0]:
            (upper, upper_y), (lower, lower_y) = attachments
            by_id = {node['id']: node for node in nodes}
            upper_x = by_id[upper]['bbox'][0]
            lower_x = by_id[lower]['bbox'][0]
            route = [by_id[upper]['center'], [upper_x, upper_y],
                     [x, upper_y], [x, lower_y], [lower_x, lower_y],
                     by_id[lower]['center']]
            graph.add_edge(upper, lower, route=route,
                           detection='outer_left_return')
    return graph


def trace_filled_box_left_returns(nodes, image, graph):
    """Trace a pale blue return outside filled boxes, including slight rotation."""
    if len(nodes) < 3:
        return graph
    height, width = image.shape[:2]
    centers = np.asarray([node['center'] for node in nodes])
    if (np.ptp(centers[:, 0]) > np.ptp(centers[:, 1]) * 3 and
            all(node['bbox'][3] > node['bbox'][2] * 1.5 for node in nodes)):
        for clockwise in (False, True):
            rotated = cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE if clockwise
                                 else cv2.ROTATE_90_COUNTERCLOCKWISE)
            transformed = []
            for node in nodes:
                x,y,w,h = node['bbox']
                rx,ry,rw,rh = (height-y-h,x,h,w) if clockwise else (y,width-x-w,h,w)
                transformed.append(dict(node,bbox=[rx,ry,rw,rh],
                                        center=[rx+rw//2,ry+rh//2]))
            trace_filled_box_left_returns(transformed, rotated, graph)
            wires = graph.graph.get('return_wires', [])
            if wires:
                for wire in wires:
                    wire['route'] = ([[point[1], height-1-point[0]] for point in wire['route']]
                                     if clockwise else
                                     [[width-1-point[1], point[0]] for point in wire['route']])
                return graph
        return graph
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    blue = cv2.inRange(hsv, np.array([90, 20, 80], np.uint8),
                       np.array([135, 255, 255], np.uint8))
    lines = cv2.HoughLinesP(blue, 1, np.pi / 180, threshold=15,
                            minLineLength=height * .12, maxLineGap=15)
    if lines is None:
        return graph
    blue_strength = image[:, :, 0].astype(np.float32) - image[:, :, 2].astype(np.float32)
    segments = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        x1, y1, x2, y2 = map(int, (x1, y1, x2, y2))
        if y1 > y2:
            x1, y1, x2, y2 = x2, y2, x1, y1
        dy = y2-y1
        if dy < height * .12 or abs(x2-x1) > dy * .24:
            continue
        segments.append((x1,y1,x2,y2))
    # Blur can split one return channel into overlapping Hough segments.
    merged = []
    for x1,y1,x2,y2 in sorted(segments,key=lambda item:item[1]):
        slope=(x2-x1)/(y2-y1)
        for index,(ax,ay,bx,by) in enumerate(merged):
            other_slope=(bx-ax)/(by-ay)
            if (abs(slope-other_slope)<.04 and y1<=by+height*.05 and
                    abs((ax+other_slope*(y1-ay))-x1)<5):
                if y2>by:
                    merged[index]=(ax,ay,x2,y2)
                break
        else:
            merged.append((x1,y1,x2,y2))
    found = []
    for x1, y1, x2, y2 in merged:
        dy=y2-y1
        if dy < height*.16:
            continue
        slope = (x2-x1)/dy
        def line_x(y):
            return x1 + slope * (y-y1)
        for upper in nodes:
            ux, uy, uw, uh = upper['bbox']
            for lower in nodes:
                lx, ly, lw, lh = lower['bbox']
                if (upper['id'] == lower['id'] or uy >= ly or
                        not graph.has_edge(upper['id'], lower['id'])):
                    continue
                def best_arm(box_x, box_y, box_h):
                    first = max(y1-3, round(box_y+box_h*.2))
                    last = min(y2+3, round(box_y+box_h))
                    best = (float('-inf'), None, None)
                    for y in range(first, last+1):
                        x = line_x(y)
                        gap = box_x-x
                        if gap < 20 or gap > width*.25:
                            continue
                        xs = np.linspace(x+3, box_x-3, max(8, round(gap)))
                        ys = y - slope*(xs-x)
                        xi = np.clip(np.rint(xs).astype(int), 0, width-1)
                        yi = np.clip(np.rint(ys).astype(int), 0, height-1)
                        strength = float(np.mean(blue_strength[yi, xi]))
                        if strength > best[0]:
                            best = (strength, round(x), y)
                    return best
                upper_score, upper_x, upper_y = best_arm(ux, uy, uh)
                lower_score, lower_x, lower_y = best_arm(lx, ly, lh)
                if upper_y is None or lower_y is None or lower_y-upper_y < height*.08:
                    continue
                if upper_score < 4 or lower_score < 3:
                    continue
                if any(other['id'] not in (upper['id'], lower['id']) and
                       other['bbox'][0] < min(ux, lx) and
                       other['bbox'][1] < lower_y and
                       other['bbox'][1]+other['bbox'][3] > upper_y
                       for other in nodes):
                    continue
                found.append({'from': lower['id'], 'to': upper['id'],
                              'route': [lower['center'], [lx, lower_y],
                                        [lower_x, lower_y], [upper_x, upper_y],
                                        [ux, upper_y], upper['center']],
                              'detection': 'filled_box_left_return',
                              'direction_basis': 'graph_topology'})
    if found:
        existing = graph.graph.get('return_wires', [])
        graph.graph['return_wires'] = list({(wire['from'], wire['to']): wire
                                            for wire in [*existing, *found]}.values())
    return graph


def trace_bottom_bus_returns(nodes, image, graph):
    """Trace a colored bottom return bus without turning the bus into a node."""
    if len(nodes)<6:
        return graph
    height,width=image.shape[:2]
    hsv=cv2.cvtColor(image,cv2.COLOR_BGR2HSV)
    ink=cv2.inRange(hsv,np.array([85,20,80],np.uint8),
                    np.array([125,255,255],np.uint8))
    lines=cv2.HoughLinesP(ink,1,np.pi/180,threshold=45,
                           minLineLength=round(width*.5),maxLineGap=25)
    if lines is None:
        return graph
    bottom=max(node['bbox'][1]+node['bbox'][3] for node in nodes)
    buses=[(min(int(x1),int(x2)),max(int(x1),int(x2)),round((int(y1)+int(y2))/2))
           for x1,y1,x2,y2 in lines.reshape(-1,4)
           if abs(int(y1)-int(y2))<=4 and
           min(int(y1),int(y2))>bottom+10]
    if not buses:
        return graph
    left,right,bus_y=max(buses,key=lambda item:item[1]-item[0])
    verticals=cv2.HoughLinesP(ink,1,np.pi/180,threshold=35,
                              minLineLength=round(height*.15),maxLineGap=20)
    if verticals is None:
        return graph
    columns=[(round((int(x1)+int(x2))/2),min(int(y1),int(y2)),max(int(y1),int(y2)))
             for x1,y1,x2,y2 in verticals.reshape(-1,4)
             if abs(int(x1)-int(x2))<=4 and
             max(int(y1),int(y2))>=bus_y-5]
    left_lines=[item for item in columns if abs(item[0]-left)<=5 and
                item[1]<bus_y-height*.25]
    if not left_lines:
        return graph
    return_top=min(item[1] for item in left_lines)
    wide=cv2.dilate(ink,np.ones((3,3),np.uint8))
    def horizontal(y,x1,x2):
        a,b=sorted((round(x1),round(x2)))
        if b-a<20:
            return 0.0
        region=wide[max(0,y-2):min(height,y+3),max(0,a):min(width,b)]
        return float(np.mean(np.any(region>0,axis=0))) if region.size else 0.0
    def vertical(x,y1,y2):
        a,b=sorted((round(y1),round(y2)))
        if b-a<8:
            return 0.0
        region=wide[max(0,a):min(height,b),max(0,x-3):min(width,x+4)]
        return float(np.mean(np.any(region>0,axis=1))) if region.size else 0.0
    targets=[node for node in nodes if node['shape']=='diamond' and
             node['bbox'][1]>return_top and node['bbox'][1]-return_top<height*.06 and
             abs(node['center'][0]-left)>25 and
             horizontal(return_top,left,node['center'][0])>=.8 and
             vertical(node['center'][0],return_top,node['bbox'][1])>=.7]
    if len(targets)!=1:
        return graph
    target=targets[0]
    returns=[]
    for node in nodes:
        if node['id']==target['id']:
            continue
        x,y,w,h=node['bbox']
        if y+h>=bus_y-5 or not left<x+w/2<right:
            continue
        center_x=node['center'][0]
        # A symbol below this port means the wire first enters that symbol.
        if not any(other['id']!=node['id'] and other['bbox'][1]>=y+h-2 and
                   other['bbox'][1]<bus_y and
                   other['bbox'][0]<=center_x<=other['bbox'][0]+other['bbox'][2]
                   for other in nodes):
            if vertical(center_x,y+h+2,bus_y-2)>=.8:
                returns.append((node,center_x,node['center'][1],False))
                continue
        if node['shape']!='diamond':
            continue
        right_port=x+w
        for branch_x,top,end in columns:
            if not (branch_x>right_port+20 and branch_x<right and
                    y-5<=top<=y+h+5 and end>=bus_y-5):
                continue
            branch_y=node['center'][1]
            if horizontal(branch_y,right_port,branch_x)<.8:
                continue
            if any(other['id']!=node['id'] and other['bbox'][0]<branch_x and
                   other['bbox'][0]+other['bbox'][2]>right_port and
                   other['bbox'][1]<=branch_y<=other['bbox'][1]+other['bbox'][3]
                   for other in nodes):
                continue
            returns.append((node,branch_x,branch_y,True))
            break
    for node,branch_x,branch_y,side in returns:
        start=[node['center']]
        if side:
            start.extend([[node['bbox'][0]+node['bbox'][2],branch_y],
                          [branch_x,branch_y]])
        else:
            start.append([branch_x,node['bbox'][1]+node['bbox'][3]])
        graph.graph.setdefault('return_wires',[]).append({
            'from':node['id'],'to':target['id'],
            'route':start+[[branch_x,bus_y],[left,bus_y],[left,return_top],
                           [target['center'][0],return_top],target['center']],
            'detection':'colored_bottom_return_bus',
            'direction_basis':'graph_topology'})
    return graph


def trace_outer_right_returns(nodes, binary, graph):
    """Trace a right-hand return channel with two visible horizontal arms."""
    if len(nodes) < 3:
        return graph
    height, width = binary.shape[:2]
    lines = cv2.HoughLinesP(binary, 1, np.pi/180, threshold=18,
                            minLineLength=max(50, height//20), maxLineGap=16)
    if lines is None:
        return graph
    segments = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        if abs(int(x1)-int(x2)) <= 20 and abs(int(y1)-int(y2)) >= height*.09:
            segments.append(((int(x1)+int(x2))//2, min(int(y1),int(y2)),
                             max(int(y1),int(y2))))
    groups = [dict(x=x,lo=lo,hi=hi) for x,lo,hi in segments]
    changed = True
    while changed:
        changed = False
        for i in range(len(groups)):
            for j in range(i+1,len(groups)):
                a,b = groups[i],groups[j]
                overlap = min(a['hi'],b['hi'])-max(a['lo'],b['lo'])
                close_ends = max(a['lo'],b['lo'])-min(a['hi'],b['hi']) <= 20
                if abs(a['x']-b['x']) <= 20 and (overlap >= 40 or close_ends):
                    a['x'] = round((a['x']+b['x'])/2)
                    a['lo'] = min(a['lo'],b['lo'])
                    a['hi'] = max(a['hi'],b['hi'])
                    groups.pop(j)
                    changed = True
                    break
            if changed:
                break

    for channel in groups:
        x, lo, hi = channel['x'], channel['lo'], channel['hi']
        if hi-lo < height*.25:
            continue
        crossing = [n for n in nodes if n['bbox'][1] <= hi and
                    n['bbox'][1]+n['bbox'][3] >= lo]
        if not crossing or any(x-n['bbox'][0]-n['bbox'][2] < 40 for n in crossing):
            continue
        attachments = []
        lower_options = []
        for end in (lo,hi):
            options = []
            for node in nodes:
                nx0,ny,nw,nh = node['bbox']
                if x-(nx0+nw) < 55:
                    continue
                for y in range(max(0,end-15),min(height,end+16),2):
                    gap = max(ny-y,y-(ny+nh),0)
                    if gap > 20:
                        continue
                    a,b = nx0+nw+2,x-3
                    if b-a < 35:
                        continue
                    row = binary[max(0,y-2):min(height,y+3),a:b]
                    support = float(np.mean(np.any(row>0,axis=0))) if row.size else 0.0
                    if support >= .82:
                        options.append((gap,-support,node['id'],y))
            options.sort()
            if not options:
                break
            if end == lo and len({item[2] for item in options
                                  if item[0] <= options[0][0]+8}) > 1:
                break
            if end == hi:
                lower_options = options
            attachments.append((options[0][2],options[0][3]))
        if len(attachments) != 2 or attachments[0][0] == attachments[1][0]:
            continue
        (upper,upper_y),(lower,lower_y) = attachments
        by_id = {node['id']:node for node in nodes}
        ux,_,uw,_ = by_id[upper]['bbox']
        lx,_,lw,_ = by_id[lower]['bbox']
        route = [by_id[upper]['center'],[ux+uw,upper_y],[x,upper_y],
                 [x,lower_y],[by_id[lower]['center'][0],lower_y],
                 by_id[lower]['center']]
        graph.add_edge(upper,lower,route=route,detection='outer_right_return')
        # A junction on the lower arm can meet another symbol through a short
        # vertical stub. Require actual ink on that stub before adding it.
        for other in {item[2] for item in lower_options
                      if item[2] != lower and item[0] <= lower_options[0][0]+10}:
            node = by_id[other]
            cx, _ = node['center']
            _, ny, _, nh = node['bbox']
            best = min((item for item in lower_options if item[2] == other),
                       key=lambda item: (item[0],item[1]))
            other_y = best[3]
            if other_y <= ny+nh or other_y-(ny+nh) > 24:
                continue
            stub = binary[ny+nh:other_y+1,max(0,cx-2):min(width,cx+3)]
            if stub.size and np.mean(np.any(stub>0,axis=1)) >= .7:
                branch_route = [by_id[upper]['center'],[ux+uw,upper_y],
                                [x,upper_y],[x,other_y],[cx,other_y],
                                node['center']]
                graph.add_edge(upper,other,route=branch_route,
                               detection='outer_right_branch')
    return graph


def trace_inner_left_returns(nodes, binary, graph):
    """Join a long left loop that feeds a downstream symbol at a junction."""
    if len(nodes) < 4:
        return graph
    height, width = binary.shape[:2]
    lines = cv2.HoughLinesP(binary, 1, np.pi/180, threshold=18,
                            minLineLength=max(50,height//20), maxLineGap=16)
    if lines is None:
        return graph
    leftmost = min(node['bbox'][0] for node in nodes)
    median_x = float(np.median([node['center'][0] for node in nodes]))

    def horizontal_support(a,b,y):
        lo,hi = sorted((a,b))
        if hi-lo < 40:
            return 0.0
        row = binary[max(0,y-2):min(height,y+3),max(0,lo):min(width,hi)]
        return float(np.mean(np.any(row>0,axis=0))) if row.size else 0.0

    for x1,y1,x2,y2 in sorted(lines.reshape(-1,4),
                              key=lambda line: abs(int(line[3])-int(line[1])),reverse=True):
        x1,y1,x2,y2 = map(int,(x1,y1,x2,y2))
        if y1 > y2:
            x1,x2,y1,y2 = x2,x1,y2,y1
        if (y2-y1 < height*.35 or abs(x2-x1) > width*.04 or
                not leftmost+40 < (x1+x2)/2 < median_x-70):
            continue
        upper_options = []
        for node in nodes:
            nx0,ny,nw,nh = node['bbox']
            if nx0-x1 < 55 or ny < y1+5 or ny > y1+45:
                continue
            for y in range(max(0,y1-3),min(height,y1+21),2):
                gap = ny-y
                if not 5 <= gap <= 25:
                    continue
                support = horizontal_support(x1+3,nx0-2,y)
                if support < .72:
                    continue
                cx = node['center'][0]
                stub = binary[y:ny+1,max(0,cx-3):min(width,cx+4)]
                vertical = float(np.mean(np.any(stub>0,axis=1))) if stub.size else 0.0
                if vertical >= .7:
                    upper_options.append((gap,-support,node['id'],y))
        lower_options = []
        for node in nodes:
            nx0,ny,nw,nh = node['bbox']
            if nx0-x2 < 55 or not ny-12 <= y2 <= ny+nh+12:
                continue
            for y in range(max(0,y2-20),min(height,y2+4),2):
                gap = max(ny-y,y-(ny+nh),0)
                support = horizontal_support(x2+3,nx0-2,y)
                if support >= .72 and gap <= 12:
                    lower_options.append((gap,-support,node['id'],y))
        upper_options.sort()
        lower_options.sort()
        if not upper_options or not lower_options:
            continue
        upper,upper_y = upper_options[0][2:4]
        lower,lower_y = lower_options[0][2:4]
        if upper == lower or (len({item[2] for item in upper_options
                                  if item[0] <= upper_options[0][0]+5}) > 1):
            continue
        by_id = {node['id']:node for node in nodes}
        route = [by_id[upper]['center'],[by_id[upper]['center'][0],upper_y],
                 [x1,upper_y],[x2,lower_y],
                 [by_id[lower]['bbox'][0],lower_y],by_id[lower]['center']]
        graph.add_edge(upper,lower,route=route,
                       detection='inner_left_junction_return')
        break
    return graph


def trace_parallel_decision_return(nodes, binary, graph):
    """Record a second wire from a lower process back to the same decision.

    A simple undirected graph already has the decision-process pair, so this
    route is stored separately instead of overwriting the downward edge.
    """
    height, width = binary.shape[:2]
    if len(nodes) < 3:
        return graph
    lines = cv2.HoughLinesP(binary, 1, np.pi/180, threshold=18,
                            minLineLength=max(40,height//24), maxLineGap=16)
    if lines is None:
        return graph
    segments = []
    for x1,y1,x2,y2 in lines.reshape(-1,4):
        if abs(int(x1)-int(x2)) <= 10 and abs(int(y1)-int(y2)) >= height*.09:
            segments.append(((int(x1)+int(x2))//2,
                             min(int(y1),int(y2)),max(int(y1),int(y2))))
    groups = []
    for x,lo,hi in sorted(segments):
        nearby = [group for group in groups if abs(group[0]-x) <= 6 and
                  lo <= group[2]+20 and hi >= group[1]-20]
        if nearby:
            group = nearby[0]
            group[1],group[2] = min(group[1],lo),max(group[2],hi)
        else:
            groups.append([x,lo,hi])

    def arm_score(left,right,y):
        if right-left < 30:
            return 0.0
        row = binary[max(0,y-2):min(height,y+3),left:right]
        return float(np.mean(np.any(row>0,axis=0))) if row.size else 0.0

    returns = []
    for x,lo,hi in groups:
        if not height*.18 <= hi-lo <= height*.55:
            continue
        for decision in nodes:
            if decision['shape'] != 'diamond':
                continue
            dx,dy,dw,dh = decision['bbox']
            cx = decision['center'][0]
            if dx-x < 80 or not 15 <= dy-lo <= 70:
                continue
            upper = max(((arm_score(x+3,cx-2,y),y) for y in range(max(0,lo-10),
                         min(height,lo+11),2)),default=(0,lo))
            if upper[0] < .8:
                continue
            upper_y = upper[1]
            stub = binary[upper_y:dy+1,max(0,cx-3):min(width,cx+4)]
            if not stub.size or float(np.mean(np.any(stub>0,axis=1))) < .65:
                continue
            for process in nodes:
                if process['shape'] != 'rectangle' or not graph.has_edge(decision['id'],process['id']):
                    continue
                px,py,pw,ph = process['bbox']
                if px-x < 60 or py <= dy+dh or not py-15 <= hi <= py+ph+15:
                    continue
                lower = max(((arm_score(x+3,px-2,y),y)
                             for y in range(max(0,hi-12),min(height,hi+13),2)
                             if py-15 <= y <= py+ph+15),default=(0,hi))
                if lower[0] < .8:
                    continue
                lower_y = lower[1]
                route = [process['center'],[px,lower_y],[x,lower_y],
                         [x,upper_y],[cx,upper_y],decision['center']]
                returns.append({'from':process['id'],'to':decision['id'],
                                'route':route,'detection':'left_parallel_return',
                                'direction_basis':'graph_topology'})
    if returns:
        unique = {(item['from'],item['to']):item for item in returns}
        graph.graph['return_wires'] = list(unique.values())
    return graph
