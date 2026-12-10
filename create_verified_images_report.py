"""Collect labeled, exact diagram results into one illustrated Word report."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from image_io import read_image


ROOT = Path(__file__).parent
OUTPUT = ROOT / 'Bao_cao_tong_hop_anh_nhan_dang_dung.docx'

# Each decision has an evaluation against a manually checked labels.json.
DECISIONS = [
    'results/phone_holdout_3_img5_blue_graph',
    'results/recognition_phone_audit/anht6.jpg',
    'results/anht7_fallback_review',
    'results/phone_holdout_7_anht11_fixed',
    'results/recognition_phone_audit/anhtay4.jpg',
    'results/auto_labeled_new_phone_shape_fixed',
    'results/anhw1_routed_audit',
    'results/anhw4_final_verified',
    'results/anhw5_rounded_verified',
    'results/anhw6_final',
]

# These runs have exact per-image results in an evaluation/report.json.
# The result directory supplies the corresponding visual overlay.
OTHER = [
    ('datasets/web_holdout_anhw2/anhw2.webp',
     'results/anhw2_final/evaluation/report.json', 'results/anhw2_final'),
    ('datasets/independent_web_check/flowchart1.jpg',
     'results/recognition_audit_final/flowchart1.jpg/evaluation/report.json',
     'results/recognition_audit_final/flowchart1.jpg'),
    ('datasets/web_factorial_holdout/factorial_flowchart.png',
     'results/recognition_remaining_audit/factorial_flowchart.png/evaluation/report.json',
     'results/recognition_remaining_audit/factorial_flowchart.png'),
    ('datasets/user_flowcharts/images-3.jpeg',
     'results/recognition_remaining_audit/images-3.jpeg/evaluation/report.json',
     'results/recognition_remaining_audit/images-3.jpeg'),
    ('datasets/user_flowcharts/images-4.jpeg',
     'results/recognition_audit_images4/evaluation/report.json',
     'results/recognition_audit_images4'),
    ('datasets/handdrawn_validation/lamp_flowchart.jpeg',
     'results/recognition_audit_final/lamp_flowchart.jpeg/evaluation/report.json',
     'results/recognition_audit_final/lamp_flowchart.jpeg'),
    ('datasets/phone_real_flowchart/anhthat.jpg',
     'results/anhthat_eval_hybrid/report.json', 'results/auto_check_phone_real'),
    ('datasets/new_pair_validation/handwritten_grid.png',
     'results/new_pair_evaluation/report.json', 'results/auto_check_handwritten_grid'),
    ('datasets/handdrawn_validation/loop_flowchart.jpeg',
     'results/direction_loop_eval/report.json',
     'results/recognition_audit_after/handdrawn_validation/loop_flowchart'),
    ('datasets/user_flowcharts/images-5.jpeg',
     'results/user_images5_closed_eval/report.json',
     'results/recognition_audit_after/user_flowcharts/images-5'),
    ('datasets/web_basic_flow_labeled/basic_flow_diagram.png',
     'results/web_basic_flow_evaluation/report.json',
     'results/verified_word_new/basic_flow'),
    ('datasets/external_test/er_simple_cc0.png',
     'results/external_er_evaluation/report.json', 'results/external_er_simple'),
    ('datasets/web_graph_labeled/graph_example.png',
     'results/web_graph_multigraph_eval/report.json', 'results/web_graph_multigraph'),
    ('datasets/external_test/flowchart_consensus_public_domain.png',
     'results/external_flowchart_consensus_uml_eval/report.json',
     'results/verified_word_new/consensus'),
    ('datasets/activity_pdf/page_06.png',
     'results/activity_page06_direction_tiny/report.json',
     'results/activity_page06_uml'),
    ('datasets/activity_pdf/page_08.png',
     'results/page08_after_anhw2/report.json',
     'results/verified_word_new/page08'),
]


def load_decision(folder_name):
    folder = ROOT / folder_name
    decision = json.loads((folder / 'decision.json').read_text(encoding='utf-8'))
    result = decision.get('evaluation_summary')
    assert result and result['exact'], folder
    flow = result.get('flow', {})
    assert not flow.get('direction_labeled') or flow.get('direction_exact'), folder
    source = next((p for p in (ROOT / 'datasets').rglob(Path(decision['image']).name)
                   if p.is_file()), None)
    assert source is not None, decision['image']
    preview = folder / decision['preview']
    assert preview.is_file(), preview
    return dict(name=source.name, source=source, preview=preview, evidence=folder / 'evaluation.json',
                nodes=result['expected_nodes'], edges=result['expected_edges'],
                directions=flow.get('expected_directions') if flow.get('direction_labeled') else None,
                scope='Đúng cả hướng luồng đã gán nhãn' if flow.get('direction_labeled') else
                      'Đúng ký hiệu và cặp nối; chưa có nhãn hướng',
                mode=decision.get('mode', ''), note=decision.get('note', ''))


def load_other(source_name, report_name, result_name):
    source, report_path, root = (ROOT / source_name, ROOT / report_name, ROOT / result_name)
    report = json.loads(report_path.read_text(encoding='utf-8'))
    sample = next(s for s in report['samples'] if s['image'] == source.name)
    assert sample['exact'], report_path
    assert not sample.get('edge_instances_labeled') or sample.get('edge_instances_exact'), report_path
    if sample.get('flow_edges_labeled'):
        assert sample.get('flow_direction_exact'), report_path
    elif sample.get('direction_labeled'):
        assert sample.get('direction_exact') or sample.get('flow_direction_exact'), report_path
    if (root / 'decision.json').is_file():
        decision = json.loads((root / 'decision.json').read_text(encoding='utf-8'))
        preview = root / decision['preview']
        mode = decision.get('mode', '')
    else:
        preview = root / 'directed_connections.png'
        if not preview.is_file():
            preview = root / 'connections.png'
        if not preview.is_file():
            preview = root / 'detected.png'
        mode = report.get('recognition_mode', '')
    assert source.is_file() and preview.is_file(), (source, preview)
    directions = (sample.get('flow_expected_directions') if sample.get('flow_direction_exact')
                  else sample.get('expected_directions') if sample.get('direction_exact') else None)
    if directions is not None and sample.get('direction_exact') is False:
        scope = 'Đúng hướng luồng kết hợp; đầu mũi tên trực tiếp chưa nhận đủ'
    elif directions is not None:
        scope = 'Đúng cả hướng luồng đã gán nhãn'
    else:
        scope = 'Đúng ký hiệu và cặp nối; chưa có nhãn hướng'
    return dict(name=source.name, source=source, preview=preview, evidence=report_path,
                nodes=sample['expected_nodes'], edges=sample['expected_edges'],
                directions=directions, scope=scope, mode=mode, note='')


def compact_image(path, destination):
    image = read_image(path)
    height, width = image.shape[:2]
    factor = min(1, 1800 / max(height, width))
    if factor < 1:
        image = cv2.resize(image, (round(width * factor), round(height * factor)),
                           interpolation=cv2.INTER_AREA)
    ok, encoded = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, 88])
    assert ok, path
    destination.write_bytes(encoded.tobytes())
    return destination, image.shape[1], image.shape[0]


def main():
    rows = [load_decision(path) for path in DECISIONS]
    rows += [load_other(*values) for values in OTHER]
    assert len(rows) == len({row['name'] for row in rows})
    rows.sort(key=lambda row: (row['directions'] is None, row['name']))

    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = Cm(29.7), Cm(21)
    sec.top_margin = sec.bottom_margin = Cm(1.5)
    sec.left_margin = sec.right_margin = Cm(1.6)
    normal = doc.styles['Normal']
    normal.font.name = 'Times New Roman'
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(4)

    doc.add_heading('TỔNG HỢP ẢNH ĐÃ NHẬN DẠNG KHỚP NHÃN', 0)
    doc.add_paragraph(
        f'Có {len(rows)} ảnh gốc khác nhau. Mỗi ảnh dưới đây có một kết quả đối chiếu '
        'khớp toàn bộ ký hiệu và cặp nối theo bộ nhãn đã lưu. Hướng chỉ được ghi là đúng '
        'khi bộ nhãn có hướng và phép đánh giá hướng đạt hoàn toàn. Các ảnh đã dùng để '
        'chỉnh thuật toán là kiểm tra hồi quy, không chứng minh độ chính xác trên ảnh mới độc lập.')
    doc.add_paragraph('Ảnh do chương trình tạo và các biến thể thu nhỏ, xoay, mờ, nhiễu không được tính thành ảnh gốc mới.')
    table = doc.add_table(rows=1, cols=5)
    table.style = 'Table Grid'
    for cell, text in zip(table.rows[0].cells,
                          ('STT', 'Ảnh', 'Ký hiệu đúng', 'Cặp nối đúng', 'Hướng được đối chiếu')):
        cell.text = text
    for number, row in enumerate(rows, 1):
        for cell, value in zip(table.add_row().cells,
                               (str(number), row['name'], f"{row['nodes']}/{row['nodes']}",
                                f"{row['edges']}/{row['edges']}",
                                f"{row['directions']}/{row['directions']}" if row['directions']
                                else 'Chưa có nhãn hướng')):
            cell.text = value

    with TemporaryDirectory(prefix='xla_word_images_') as temp:
        temp = Path(temp)
        for number, row in enumerate(rows, 1):
            doc.add_page_break()
            doc.add_heading(f"{number}. {row['name']}", 1)
            doc.add_paragraph(
                f"Đối chiếu: {row['nodes']}/{row['nodes']} ký hiệu đúng vị trí và loại; "
                f"{row['edges']}/{row['edges']} cặp nối đúng. {row['scope']}. "
                f"Phương án: {row['mode']}.")
            picture_table = doc.add_table(rows=2, cols=2)
            picture_table.autofit = False
            for col, label in enumerate(('Ảnh gốc', 'Ảnh kết quả nhận dạng')):
                picture_table.cell(0, col).text = label
                path, width, height = compact_image(
                    row['source'] if col == 0 else row['preview'], temp / f'{number}_{col}.jpg')
                scale = min(12.4 / width, 13.2 / height)
                paragraph = picture_table.cell(1, col).paragraphs[0]
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                paragraph.add_run().add_picture(str(path), width=Cm(width * scale),
                                                height=Cm(height * scale))
            doc.add_paragraph(f"Nguồn ảnh: {row['source'].relative_to(ROOT)}")
            doc.add_paragraph(f"Bằng chứng đánh giá: {row['evidence'].relative_to(ROOT)}")
            if row['note']:
                doc.add_paragraph(f"Lưu ý của chương trình: {row['note']}")
        doc.save(OUTPUT)
    print(f'{OUTPUT} — {len(rows)} ảnh gốc')


if __name__ == '__main__':
    main()
