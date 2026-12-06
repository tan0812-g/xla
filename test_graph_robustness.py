import json
import unittest
from pathlib import Path

import cv2
import numpy as np

from evaluate import score, score_edge_instances
from image_io import read_image
from main import extract_graph


class GraphRobustnessTests(unittest.TestCase):
    def test_parallel_edges_and_loop_survive_resize_shadow_and_rotation(self):
        folder = Path(__file__).parent / 'datasets/web_graph_labeled'
        original = read_image(folder / 'graph_example.png')
        truth = json.loads((folder / 'labels.json').read_text(encoding='utf-8'))['samples'][0]
        variants = [
            ('original', original, False, 1, 1),
            ('smaller', cv2.resize(original, None, fx=.7, fy=.7, interpolation=cv2.INTER_AREA), False, .7, .7),
            ('shadow', np.uint8(np.clip(original.astype(float) *
                                   np.linspace(.55, 1, original.shape[1])[None, :, None], 0, 255)), True, 1, 1),
        ]
        for name, image, adaptive, sx, sy in variants:
            labeled = dict(truth, size=[image.shape[1], image.shape[0]],
                           nodes=[dict(node, center=[round(node['center'][0]*sx),
                                                     round(node['center'][1]*sy)])
                                  for node in truth['nodes']])
            for angle in (0, 90, 180, 270):
                with self.subTest(variant=name, angle=angle):
                    rotation = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180,
                                270: cv2.ROTATE_90_COUNTERCLOCKWISE}
                    rotated = cv2.rotate(image, rotation[angle]) if angle else image
                    if angle:
                        width, height = image.shape[1], image.shape[0]
                        def turn(center):
                            x, y = center
                            if angle == 90:
                                return [height-1-y, x]
                            if angle == 180:
                                return [width-1-x, height-1-y]
                            return [y, width-1-x]
                        labeled_rotated = dict(labeled, size=[rotated.shape[1], rotated.shape[0]],
                                               nodes=[dict(node, center=turn(node['center']))
                                                      for node in labeled['nodes']])
                    else:
                        labeled_rotated = labeled
                    binary, nodes, graph, _ = extract_graph(rotated, graph_mode=True, adaptive=adaptive)
                    tolerance = min(rotated.shape[:2]) * .02
                    self.assertTrue(score(nodes, graph.edges(), labeled_rotated, tolerance)['exact'])
                    self.assertTrue(score_edge_instances(nodes, binary, labeled_rotated,
                                                          tolerance)['edge_instances_exact'])


if __name__ == '__main__':
    unittest.main()
