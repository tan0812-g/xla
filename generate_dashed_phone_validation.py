"""Generate repeatable phone-like captures of the independent dashed chart."""

import json
from pathlib import Path

import cv2
import numpy as np

from photo import prepare_photo


def generate(output_dir: Path):
    root = Path(__file__).parent
    source_dir = root/'datasets'/'dashed_validation'
    source = cv2.imread(str(source_dir/'flowchart.png'))
    truth = json.loads((source_dir/'labels.json').read_text())['samples'][0]
    height, width = source.shape[:2]
    source_corners = np.float32([[0, 0], [width-1, 0],
                                 [width-1, height-1], [0, height-1]])
    raw_dir, prepared_dir = output_dir/'raw', output_dir/'prepared'
    raw_dir.mkdir(parents=True, exist_ok=True)
    prepared_dir.mkdir(parents=True, exist_ok=True)
    variants = [
        ('clear', [[105, 115], [650, 95], [665, 655], [90, 665]], 0, 0),
        ('shadow', [[125, 100], [620, 80], [680, 650], [80, 660]], 3, .25),
        ('ruled', [[95, 105], [615, 85], [640, 645], [80, 660]], 0, 0),
    ]
    samples, raw_samples, manifest = [], [], []
    for name, points, blur, shade in variants:
        photo_corners = np.float32(points)
        to_photo = cv2.getPerspectiveTransform(source_corners, photo_corners)
        canvas = np.full((760, 760, 3), 60, np.uint8)
        page = source
        if name == 'ruled':
            page = np.full_like(source, 220)
            for y in range(25, height, 32):
                cv2.line(page, (0, y), (width-1, y), (165, 165, 165), 1)
            cv2.line(page, (70, 0), (70, height-1), (150, 150, 150), 1)
            ink = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY) < 180
            page[ink] = source[ink]
        warped = cv2.warpPerspective(page, to_photo, (760, 760))
        page_mask = cv2.warpPerspective(np.full((height, width), 255, np.uint8),
                                         to_photo, (760, 760)) > 0
        canvas[page_mask] = warped[page_mask]
        if shade:
            gradient = np.linspace(1-shade, 1, 760, dtype=np.float32)
            canvas = np.clip(canvas.astype(np.float32)*gradient[None, :, None],
                             0, 255).astype(np.uint8)
        if blur:
            canvas = cv2.GaussianBlur(canvas, (blur, blur), .6)
        filename = f'{name}.png'
        cv2.imwrite(str(raw_dir/filename), canvas)
        prepared, info = prepare_photo(canvas)
        if not info['page_rectified']:
            raise ValueError(f'Cannot find page in generated photo: {name}')
        cv2.imwrite(str(prepared_dir/filename), prepared)
        page_corners = np.float32(info['page_corners'])
        page_width, page_height = info['size']
        target = np.float32([[0, 0], [page_width-1, 0],
                             [page_width-1, page_height-1], [0, page_height-1]])
        to_prepared = cv2.getPerspectiveTransform(page_corners, target)
        nodes, raw_nodes = [], []
        for node in truth['nodes']:
            point = np.float32([[node['center']]])
            photo_point = cv2.perspectiveTransform(point, to_photo)
            corrected_point = cv2.perspectiveTransform(photo_point, to_prepared)[0, 0]
            raw_nodes.append(dict(id=node['id'], shape=node['shape'],
                                  center=photo_point[0, 0].tolist()))
            nodes.append(dict(id=node['id'], shape=node['shape'],
                              center=corrected_point.tolist()))
        samples.append(dict(image=filename, size=info['size'], labeled=True,
                            nodes=nodes, edges=truth['edges']))
        raw_samples.append(dict(image=filename, size=[760, 760], labeled=True,
                                nodes=raw_nodes, edges=truth['edges']))
        manifest.append(dict(image=filename, **info))
    labels = {'description': 'Synthetic phone-like captures; labels transformed from independent chart geometry, not real phone photos.',
              'samples': samples}
    (prepared_dir/'labels.json').write_text(json.dumps(labels, indent=2), encoding='utf-8')
    raw_labels = dict(labels, samples=raw_samples)
    (raw_dir/'labels.json').write_text(json.dumps(raw_labels, indent=2), encoding='utf-8')
    (output_dir/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return prepared_dir/'labels.json'


if __name__ == '__main__':
    generate(Path(__file__).parent/'datasets'/'dashed_phone_validation')
