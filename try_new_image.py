"""Compare flowchart modes on one unlabelled photo without claiming accuracy."""
import argparse
import csv
from datetime import datetime
from html import escape
import json
from pathlib import Path
import uuid

import cv2
import numpy as np

from image_io import read_image
from main import run
from photo import orient_and_crop


MODES = {
    'standard': dict(),
    'open_strokes': dict(open_strokes=True),
    'blue_ink': dict(open_strokes=True, blue_ink=True),
    'blue_ink_strong': dict(open_strokes=True, blue_ink=True,
                            blue_ink_saturation=20),
    'ruled_hybrid': dict(remove_rules=True, hybrid_strokes=True),
    'adaptive_close': dict(adaptive=True, close_gaps=True),
    'digital_adaptive': dict(photo=False, adaptive=True),
    'digital_straight': dict(photo=False, adaptive=True, digital_straight=True),
    'digital_upscaled': dict(photo=False, adaptive=True, close_gaps=True,
                             digital_upscale=2),
    'digital_filled': dict(photo=False, digital_filled=True),
    'native_adaptive': dict(photo=False, adaptive=True),
    'native_standard': dict(photo=False),
    'native_open_strokes': dict(photo=False, open_strokes=True),
}


def suggest_review_first(rows):
    """Suggest a unique structurally plausible trial, never an accuracy claim."""
    def tier(row):
        if (row['status'] != 'ok' or not row['connected'] or
                row['node_count'] < 3 or row['edge_count'] < row['node_count']-1 or
                not row['flow_complete']):
            return 0
        return 2 if row['flow_status'] == 'passes_simple_rules' else 1

    best = max((tier(row) for row in rows), default=0)
    choices = [row for row in rows if tier(row) == best] if best else []
    if len(choices) != 1:
        return None, ('Chưa có một chế độ nổi bật theo cấu trúc; cần xem từng ảnh đánh dấu.'
                      if choices else 'Chưa có kết quả đủ liên thông và đầy đủ cạnh để gợi ý.')
    chosen = choices[0]
    reason = ('Đồ thị liên thông, có đủ cạnh và phù hợp quy tắc lưu đồ cơ bản.'
              if best == 2 else
              'Đồ thị liên thông, đủ cạnh và đã gán hướng giả thuyết; quy tắc lưu đồ còn cảnh báo.')
    if chosen['possibly_blurred'] or not chosen['page_rectified']:
        reason += ' Cần kiểm tra độ nét hoặc vùng trang trên ảnh đầu ra.'
    return chosen['mode'], reason


def compare_image(image_path: Path, output_parent: Path, *, modes=None,
                  rotate: int = 0, crop=None):
    image_path = Path(image_path)
    output_parent = Path(output_parent)
    image=read_image(image_path)
    selected = list(MODES if modes is None else modes)
    if modes is None and (rotate or crop is not None or
            np.mean(cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)>=245)<.9 or
            np.mean(cv2.cvtColor(image,cv2.COLOR_BGR2HSV)[:,:,1]<20)<.95):
        selected.remove('digital_adaptive')
        selected.remove('digital_straight')
        selected.remove('digital_upscaled')
    if modes is None and min(image.shape[:2]) >= 600 and 'digital_upscaled' in selected:
        selected.remove('digital_upscaled')
    if modes is None and min(image.shape[:2]) < 600 and 'digital_straight' in selected:
        selected.remove('digital_straight')
    if modes is None and (rotate or crop is not None or
            np.mean(cv2.cvtColor(image, cv2.COLOR_BGR2HSV)[:, :, 1] >= 55) < .04):
        selected.remove('digital_filled')
    # Keep high-resolution photos on the existing photo pipeline, which
    # resizes them before running the contour and stroke detectors.
    if modes is None and (rotate or crop is not None or max(image.shape[:2]) > 1600):
        selected.remove('native_adaptive')
        selected.remove('native_open_strokes')
        selected.remove('native_standard')
    if modes is None and 'digital_adaptive' in selected:
        selected.remove('native_adaptive')
    if not selected or len(selected) != len(set(selected)) or any(name not in MODES for name in selected):
        raise ValueError('Danh sách chế độ không hợp lệ hoặc bị lặp.')
    # Fail before creating an output directory for an unreadable source.
    orient_and_crop(image, rotate, crop)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output = output_parent / f'{image_path.stem}_{stamp}_{uuid.uuid4().hex[:8]}'
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    eligible_rows = []
    for name in selected:
        if (modes is None and name in ('digital_filled', 'native_adaptive', 'native_standard', 'native_open_strokes')
                and suggest_review_first(eligible_rows)[0]):
            continue
        native = None
        if modes is None and name == 'digital_straight':
            native = next(row for row in rows if row['mode'] == 'digital_adaptive')
            if native['connected'] and native['flow_complete']:
                continue
        folder = output / name
        row = dict(mode=name, status='error', node_count=None, edge_count=None,
                   return_wire_count=None,
                   cycle_count=None, visual_directions=None, inferred_directions=None,
                   flow_status=None, flow_complete=None, connected=None,
                   page_rectified=None, ruled_paper=None,
                   possibly_blurred=None, warnings=[], error=None,
                   result=f'{name}/report.html')
        try:
            options=dict(MODES[name])
            use_photo=options.pop('photo',True)
            result = run(image_path, folder, quiet=True, photo=use_photo, uml=True,
                         infer_topology=True, rotate=rotate, crop=crop,
                         **options)
            summary = result['summary']
            photo = result.get('photo_preprocessing') or {}
            flow = summary['flow_hypothesis']
            row.update(status='ok', node_count=summary['node_count'],
                       edge_count=summary['edge_count'],
                       return_wire_count=summary['return_wire_count'],
                       cycle_count=summary['cycle_count'],
                       visual_directions=flow['visual_edge_count'],
                       inferred_directions=flow['inferred_edge_count'],
                       flow_status=flow['status'],
                       flow_complete=flow['complete'], connected=summary['connected'],
                       page_rectified=photo.get('page_rectified'),
                       ruled_paper=photo.get('ruled_paper'),
                       possibly_blurred=photo.get('possibly_blurred'),
                       warnings=summary['warnings'])
            if (name.startswith('native_') and flow['status'] == 'issues'
                    and result['nodes'] and all(node['shape'] == 'diamond' for node in result['nodes'])):
                row['warnings'] = [*row['warnings'],
                                   'Chỉ tìm được hình thoi và cấu trúc luồng còn thiếu các khối khác.']
            elif native and native['status'] == 'ok' and row['edge_count'] < native['edge_count']:
                row['warnings'] = [*row['warnings'],
                                   'Dò đoạn thẳng giữ được ít cặp nối hơn chế độ ảnh số ban đầu.']
            else:
                eligible_rows.append(row)
        except Exception as exc:
            row['error'] = str(exc)
        rows.append(row)
        print(f'{name}: {row["status"]}' +
              (f' ({row["node_count"]} nút, {row["edge_count"]} cạnh)' if row['status'] == 'ok' else ''))
    review_first, selection_reason = suggest_review_first(eligible_rows)
    report = dict(image=str(image_path.resolve()), modes=[row['mode'] for row in rows],
                  note='Các chế độ là phương án để đối chiếu; số nút/cạnh và quy tắc luồng không chứng minh độ chính xác. Muốn đo đúng sai phải gán nhãn ảnh mới rồi dùng evaluate.py.',
                  review_first=review_first, selection_reason=selection_reason,
                  results=rows)
    (output / 'comparison.json').write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                             encoding='utf-8')
    columns = ['mode','status','node_count','edge_count','return_wire_count','cycle_count',
               'visual_directions','inferred_directions','flow_status','flow_complete','connected',
               'page_rectified','ruled_paper','possibly_blurred','error','result']
    with (output / 'comparison.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows({key: row[key] for key in columns} for row in rows)
    cards = []
    for row in rows:
        name = escape(row['mode'])
        if row['status'] == 'ok':
            fields = (f'{row["node_count"]} nút · {row["edge_count"]} cặp nút nối · '
                      f'{row["return_wire_count"]} dây quay lại song song · '
                      f'{row["cycle_count"]} chu trình vô hướng · '
                      f'{row["visual_directions"]} hướng nhìn thấy · '
                      f'{row["inferred_directions"]} hướng suy luận')
            flags = (f'Nắn trang: {row["page_rectified"]}; giấy kẻ: {row["ruled_paper"]}; '
                     f'có thể mờ: {row["possibly_blurred"]}; kiểm tra luồng: {row["flow_status"]}')
            marker = ' <small>(xem trước)</small>' if row['mode'] == review_first else ''
            cards.append(f'<section><h2>{name}{marker}</h2><p>{escape(fields)}</p><p>{escape(flags)}</p>'
                         f'<a href="{name}/report.html">Báo cáo</a> · '
                         f'<a href="{name}/result.json">JSON</a>'
                         f'<div class="images"><figure><img src="{name}/detected.png" alt="Ký hiệu {name}"><figcaption>Ký hiệu</figcaption></figure>'
                         f'<figure><img src="{name}/directed_connections.png" alt="Hướng đi {name}"><figcaption>Hướng đi</figcaption></figure></div></section>')
        else:
            cards.append(f'<section><h2>{name}</h2><p>Lỗi: {escape(row["error"] or "Không rõ lỗi")}</p></section>')
    html = ('<!doctype html><html lang="vi"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Thử ảnh mới</title><style>'
            'body{font:16px system-ui,sans-serif;max-width:1200px;margin:auto;padding:20px;background:#f7f8fa}'
            'section{background:white;padding:16px;margin:18px 0;border-radius:8px}'
            '.images{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}'
            'figure{margin:0}img{width:100%;max-height:390px;object-fit:contain}'
            'figcaption{text-align:center}a{color:#185ca6}</style></head><body>'
            f'<h1>Thử ảnh mới: {escape(image_path.name)}</h1>'
            f'<p>{escape(report["note"])}</p>'
            f'<p><strong>Ưu tiên xem trước:</strong> {escape(review_first or "Chưa có")} — '
            f'{escape(selection_reason)}</p>'
            '<p><a href="comparison.csv">CSV</a> · <a href="comparison.json">JSON</a></p>'
            + ''.join(cards) + '</body></html>')
    (output / 'index.html').write_text(html, encoding='utf-8')
    print(f'Bảng đối chiếu: {output.resolve() / "index.html"}')
    return output, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Thử nhiều cách nhận lưu đồ trên một ảnh mới.')
    parser.add_argument('image', type=Path)
    parser.add_argument('--output', type=Path, default=Path('results/new_image_trials'),
                        help='Thư mục cha; mỗi lượt chạy tạo một thư mục riêng.')
    parser.add_argument('--modes', nargs='+', choices=tuple(MODES),
                        help='Chỉ chạy các chế độ được chọn; mặc định chạy cả sáu.')
    parser.add_argument('--rotate', type=int, choices=(0,90,180,270), default=0)
    parser.add_argument('--crop', nargs=4, type=int, metavar=('X','Y','WIDTH','HEIGHT'))
    args = parser.parse_args()
    try:
        output, report = compare_image(args.image, args.output,
                                       modes=args.modes, rotate=args.rotate,
                                       crop=tuple(args.crop) if args.crop else None)
    except ValueError as exc:
        parser.error(str(exc))
    raise SystemExit(1 if any(row['status'] == 'error' for row in report['results']) else 0)
