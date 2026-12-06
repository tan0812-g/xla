"""Create a separate dashed-outline flowchart for geometry regression checks."""

import json
from pathlib import Path

import cv2
import numpy as np


def generate(output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    image = np.full((420, 420, 3), 255, np.uint8)

    def dashed(points):
        points = np.asarray(points, np.int32)
        for start, end in zip(points, np.roll(points, -1, axis=0)):
            length = int(np.linalg.norm(end-start))
            direction = (end-start) / max(length, 1)
            for offset in range(0, length, 13):
                a = start + direction*offset
                b = start + direction*min(offset+8, length)
                cv2.line(image, tuple(a.astype(int)), tuple(b.astype(int)), (0, 0, 0), 1)

    oval = [(round(210+42*np.cos(angle)), round(40+20*np.sin(angle)))
            for angle in np.linspace(0, 2*np.pi, 100, endpoint=False)]
    dashed(oval)
    dashed([(150, 105), (270, 105), (270, 155), (150, 155)])
    dashed([(210, 190), (265, 235), (210, 280), (155, 235)])
    dashed([(35, 325), (145, 325), (145, 375), (35, 375)])
    dashed([(275, 325), (385, 325), (385, 375), (275, 375)])
    for start, end in [((210, 60), (210, 105)), ((210, 155), (210, 190)),
                       ((180, 260), (90, 325)), ((240, 260), (330, 325))]:
        cv2.line(image, start, end, (0, 0, 0), 1)
    cv2.imwrite(str(output_dir/'flowchart.png'), image)
    labels = {'description': 'Synthetic dashed-outline chart with independent geometry labels.',
              'samples': [{'image': 'flowchart.png', 'size': [420, 420], 'labeled': True,
                           'nodes': [
                               {'id': 10, 'shape': 'oval', 'center': [210, 40]},
                               {'id': 11, 'shape': 'rectangle', 'center': [210, 130]},
                               {'id': 12, 'shape': 'diamond', 'center': [210, 235]},
                               {'id': 13, 'shape': 'rectangle', 'center': [90, 350]},
                               {'id': 14, 'shape': 'rectangle', 'center': [330, 350]}],
                           'edges': [[10, 11], [11, 12], [12, 13], [12, 14]]}]}
    (output_dir/'labels.json').write_text(json.dumps(labels, indent=2), encoding='utf-8')


if __name__ == '__main__':
    generate(Path(__file__).parent/'datasets'/'dashed_validation')
