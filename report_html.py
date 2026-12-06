"""Trang xem kết quả một ảnh; các hình dùng đường dẫn tương đối."""
from html import escape
from pathlib import Path
from urllib.parse import quote


def write_report(result: dict, output: Path) -> Path:
    output = Path(output)
    nodes = result['nodes']
    edges = result['edges']
    summary = result['summary']
    name = escape(result['image'])
    types = {
        'linear': 'Tuyến tính', 'branching_layout': 'Phân nhánh',
        'decision_layout': 'Điều kiện', 'empty': 'Không tìm thấy ký hiệu',
        'disconnected': 'Các thành phần rời nhau', 'single_symbol': 'Một ký hiệu',
        'tree': 'Cấu trúc cây', 'undirected_cycle': 'Có chu trình vô hướng',
    }
    node_rows = '\n'.join(
        f"<tr><td>{int(n['id'])}</td><td>{escape(n['shape'])}</td>"
        f"<td>{int(n['center'][0])}, {int(n['center'][1])}</td></tr>" for n in nodes
    ) or '<tr><td colspan="3">Không có nút</td></tr>'
    has_flow_hypothesis = bool(summary.get('flow_hypothesis'))
    edge_rows = '\n'.join(
        f"<tr><td>{int(e['from'])}</td><td>{int(e['to'])}</td>"
        f"<td>{'Có đầu mũi tên' if e.get('direction') == 'arrowhead' else 'Chưa rõ'}</td>"
        + (f"<td>{int(e['flow_from'])} → {int(e['flow_to'])} "
           f"({'nhìn thấy' if e.get('flow_basis') == 'arrowhead' else 'suy luận'})</td>"
           if has_flow_hypothesis and 'flow_from' in e else '<td>Chưa suy ra</td>' if has_flow_hypothesis else '')
        + '</tr>' for e in edges
    ) or f'<tr><td colspan="{4 if has_flow_hypothesis else 3}">Không có cạnh</td></tr>'
    ids = sorted(int(node['id']) for node in nodes)
    adjacent = {node_id: set() for node_id in ids}
    for edge in edges:
        a, b = int(edge['from']), int(edge['to'])
        adjacent[a].add(b)
        adjacent[b].add(a)
    matrix_head = ''.join(f'<th scope="col">{node_id}</th>' for node_id in ids)
    matrix_rows = '\n'.join(
        '<tr><th scope="row">' + str(node_id) + '</th>' +
        ''.join(f'<td>{int(other in adjacent[node_id])}</td>' for other in ids) + '</tr>'
        for node_id in ids
    ) or '<tr><td>Không có nút</td></tr>'
    matrix_html = (f'<div class="table-scroll"><table><caption>1 = có cạnh, 0 = không có cạnh</caption>'
                   f'<thead><tr><th scope="col">ID</th>{matrix_head}</tr></thead>'
                   f'<tbody>{matrix_rows}</tbody></table></div>')
    warnings = ''.join(f'<li>{escape(message)}</li>' for message in summary.get('warnings', []))
    warning_html = f'<section><h2>Cần kiểm tra</h2><ul>{warnings}</ul></section>' if warnings else ''
    duration = (f" · <strong>Thời gian xử lý:</strong> {float(result['processing_ms']):.2f} ms"
                if 'processing_ms' in result else '')
    direction_info = ''
    if 'known_direction_edges' in summary:
        direction_info = (f"<p><strong>Hướng đã phát hiện:</strong> {int(summary['known_direction_edges'])}/{int(summary['edge_count'])} cạnh. "
                          + ('Các cạnh đều có hướng được phát hiện.' if summary['direction_complete']
                             else 'Vẫn có cạnh chưa rõ hướng; riêng đầu mũi tên nhìn thấy chưa đủ để kết luận nút bắt đầu/kết thúc.') + '</p>')
    if summary.get('topology_inferred_edges'):
        direction_info += (f"<p><strong>Hướng suy ra từ cấu trúc:</strong> "
                           f"{int(summary['topology_inferred_edges'])}/{int(summary['edge_count'])} cạnh. "
                           'Các hướng này dựa trên vị trí nút và chu trình đồ thị; không tính là phát hiện đầu mũi tên.</p>')
    if summary.get('topology_visual_conflicts'):
        direction_info += (f"<p><strong>Cần kiểm tra:</strong> "
                           f"{int(summary['topology_visual_conflicts'])} cạnh có hướng nhìn thấy "
                           'mâu thuẫn với hướng suy ra từ cấu trúc. Xem bảng bên dưới.</p>')
    conflict_rows = ''.join(
        f"<tr><td>{int(item['visual_from'])} → {int(item['visual_to'])}</td>"
        f"<td>{int(item['inferred_from'])} → {int(item['inferred_to'])}</td></tr>"
        for item in result.get('direction_conflicts', []))
    conflict_table = (f'<section><h2>Cạnh cần kiểm tra hướng</h2><table><thead><tr>'
                      '<th>Đầu mũi tên dự đoán</th><th>Suy ra từ cấu trúc</th>'
                      f'</tr></thead><tbody>{conflict_rows}</tbody></table></section>') if conflict_rows else ''
    if result.get('recognition_mode')=='graph':
        direction_info += (f"<p><strong>Cạnh riêng lẻ:</strong> {int(summary['edge_instance_count'])}; "
                           f"{int(summary['parallel_extra_edges'])} cạnh song song bổ sung; "
                           f"{int(summary['self_loop_count'])} vòng tự nối.</p>")
    flow = summary.get('flow_structure')
    flow_info = ''
    if flow:
        flow_status = {'passes_simple_rules': 'Phù hợp các quy tắc đơn giản',
                       'issues': 'Có điểm cần kiểm tra',
                       'not_checked': 'Chưa đủ dữ liệu để kiểm tra'}.get(flow['status'], flow['status'])
        details = ''.join(f'<li>{escape(issue)}</li>' for issue in flow['issues'])
        flow_info = f'<section><h2>Cấu trúc luồng</h2><p>{escape(flow_status)}</p>' + (f'<ul>{details}</ul>' if details else '') + '</section>'
    if has_flow_hypothesis:
        hypothesis = summary['flow_hypothesis']
        flow_info += (f'<section><h2>Hướng đi giả thuyết</h2>'
                      f'<p>Bắt đầu: {escape(str(hypothesis["start_nodes"]))}; '
                      f'kết thúc: {escape(str(hypothesis["end_nodes"]))}; '
                      f'chu trình có hướng: {escape(str(hypothesis["cycle_count"]))}. '
                      f'{int(hypothesis["visual_edge_count"])} cạnh có đầu mũi tên nhìn thấy, '
                      f'{int(hypothesis["inferred_edge_count"])} cạnh suy luận, '
                      f'{int(hypothesis.get("conflict_edge_count",0))} cạnh mâu thuẫn.</p>'
                      f'<p>{escape(hypothesis["note"])}</p></section>')
    pictures = [
        ('Ảnh sau tiền xử lý' if result.get('photo_preprocessing') else 'Ảnh gốc', 'original.png'),
        ('Ký hiệu phát hiện', 'detected.png'),
        ('Đường nối suy ra', 'connections.png'), ('Đồ thị', 'graph.png'),
        ('Ảnh nhị phân', 'binary.png'),
    ]
    if result.get('photo_preprocessing'):
        pictures = [('Ảnh chụp ban đầu','raw_input.png'),
                    ('Góc giấy được chọn','page_selection.png'), *pictures]
    if has_flow_hypothesis:
        pictures.insert(0, ('Hướng đi: xanh nhìn thấy, cam suy luận',
                            'directed_connections.png'))
    images = ''.join(f'<figure><img src="{source}" alt="{escape(title)}"><figcaption>{escape(title)}</figcaption></figure>'
                     for title, source in pictures)
    html = f'''<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kết quả sơ đồ: {name}</title>
<style>body{{font:16px system-ui,sans-serif;max-width:1100px;margin:auto;padding:24px;background:#f7f8fa;color:#202633}}
h1{{font-size:1.7rem}}section{{background:white;padding:18px;margin:18px 0;border-radius:10px;box-shadow:0 1px 5px #0001}}
.gallery{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}}
figure{{margin:0;border:1px solid #dde2e8;border-radius:8px;padding:10px}}
img{{display:block;width:100%;max-height:350px;object-fit:contain}}figcaption{{text-align:center;margin-top:8px}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #dde2e8;text-align:left;padding:8px}}
table caption{{text-align:left;padding:8px 0}}.table-scroll{{overflow-x:auto}}
a{{color:#185ca6}}</style></head><body>
<h1>Kết quả nhận dạng: {name}</h1>
<section><p><strong>Loại sơ đồ:</strong> {escape(types.get(summary['diagram_type'], summary['diagram_type']))}
 · <strong>Nút:</strong> {int(summary['node_count'])} · <strong>Cạnh:</strong> {int(summary['edge_count'])}
 · <strong>Liên thông:</strong> {'Có' if summary['connected'] else 'Không'}
 · <strong>Ngưỡng ảnh:</strong> {'Thích nghi' if result.get('preprocessing_mode')=='adaptive' else 'Otsu'}
 · <strong>Nối khe viền:</strong> {'Có' if result.get('gap_closing') else 'Không'}{duration}</p>
<p>Đồ thị nền vô hướng. Cạnh ghi “Có đầu mũi tên” dùng cột A → B; cạnh “Chưa rõ” chỉ là hai đầu nối, không biểu thị chiều. Bộ dò đầu mũi tên hỗ trợ sơ đồ có đường nối ngang hoặc dọc đơn giản. Chữ trong ảnh chưa được nhận dạng.</p>{direction_info}</section>
{warning_html}
{conflict_table}
{flow_info}
<section class="gallery">{images}</section>
<section><h2>Danh sách nút</h2><table><thead><tr><th>ID</th><th>Loại</th><th>Tâm (x, y)</th></tr></thead><tbody>{node_rows}</tbody></table></section>
<section><h2>Danh sách cạnh</h2><table><thead><tr><th>Đầu A</th><th>Đầu B</th><th>Hướng nhìn thấy</th>{'<th>Hướng giả thuyết</th>' if has_flow_hypothesis else ''}</tr></thead><tbody>{edge_rows}</tbody></table></section>
<section><h2>Ma trận kề</h2>{matrix_html}</section>
<section><h2>Dữ liệu</h2><p><a href="result.json">JSON</a> · <a href="adjacency.csv">Ma trận kề CSV</a> · <a href="graph.graphml">GraphML vô hướng</a> · <a href="detected_directions.graphml">GraphML các hướng đã phát hiện</a>{' · <a href="inferred_directions.graphml">GraphML hướng suy luận</a>' if summary.get('topology_inferred_edges') else ''}{' · <a href="flow_edges.csv">Danh sách hướng CSV</a> · <a href="flow_adjacency.csv">Ma trận hướng CSV</a> · <a href="flow_hypothesis.graphml">GraphML hướng giả thuyết</a>' if has_flow_hypothesis else ''}{' · <a href="multigraph.graphml">GraphML cạnh song song và vòng tự nối</a>' if result.get('recognition_mode')=='graph' else ''}</p></section>
</body></html>'''
    path = output/'report.html'
    path.write_text(html, encoding='utf-8')
    return path


def write_experiment_report(report: dict, output: Path) -> Path:
    """Trang thống kê thực nghiệm, hiển thị cả trường hợp sai."""
    output = Path(output)
    totals = report['summary']
    rows = report['samples']
    summary_rows = ''.join(
        f"<tr><td>{escape(item['variant'])}</td><td>{int(item['exact'])}/{int(item['total'])}</td>"
        f"<td>{int(item.get('direction_correct', 0))}/{int(item.get('direction_expected', 0))}</td>"
        f"<td>{int(item.get('direction_unknown', 0))}</td>"
        f"<td>{int(item.get('direction_reversed', 0))}</td>"
        f"<td>{int(item.get('direction_missing_graph_edge', 0))}</td>"
        f"<td>{int(item.get('direction_unmatched_node', 0))}</td></tr>"
        for item in totals
    )
    diagnostic_rows = ''.join(
        f"<tr><td>{escape(item['image'])}</td><td>{escape(item['variant'])}</td>"
        f"<td>{int(item['true_source'])} → {int(item['true_target'])}</td>"
        f"<td>{escape(item['status'])}</td></tr>"
        for item in report.get('direction_diagnostics', []) if item['status'] != 'correct'
    )
    detail_rows = ''.join(
        f"<tr><td>{escape(row['image'])}</td><td>{escape(row['variant'])}</td>"
        f"<td>{'Đúng' if row['exact'] else 'Sai'}</td>"
        f"<td>{int(row['matched_nodes'])}/{int(row['expected_nodes'])}</td>"
        f"<td>{int(row['correct_types'])}/{int(row['matched_nodes'])}</td>"
        f"<td>{int(row['correct_edges'])}/{int(row['expected_edges'])}</td>"
        f"<td>{str(row.get('correct_directions')) + '/' + str(row.get('expected_directions')) if row.get('direction_labeled') else 'Chưa gán nhãn'}</td>"
        f"<td>{float(row['processing_ms']):.2f}</td></tr>" for row in rows
    )
    exact = sum(item['exact'] for item in totals)
    total = sum(item['total'] for item in totals)
    html = f'''<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Thực nghiệm nhận dạng sơ đồ</title><style>
body{{font:16px system-ui,sans-serif;max-width:1100px;margin:auto;padding:24px;color:#202633;background:#f7f8fa}}
section{{background:white;padding:18px;margin:18px 0;border-radius:10px;overflow-x:auto}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #dde2e8;padding:8px;text-align:left}}
th{{background:#edf2f7}}a{{color:#185ca6}}</style></head><body>
<h1>Thực nghiệm nhận dạng sơ đồ</h1><p><strong>{exact}/{total} đồ thị đúng hoàn toàn.</strong>
Các ảnh chỉ là biến thể tổng hợp của {len(set(row['image'] for row in rows))} ảnh dùng phát triển thuật toán, không phải tập kiểm tra độc lập.
Đúng hoàn toàn yêu cầu đúng vị trí, loại ký hiệu và từng cạnh vô hướng; hướng được chấm riêng.</p>
<section><h2>Theo tình huống</h2><table><thead><tr><th>Tình huống</th><th>Đúng/Tổng</th><th>Hướng đúng</th><th>Chưa rõ</th><th>Ngược</th><th>Thiếu cạnh</th><th>Thiếu nút</th></tr></thead><tbody>{summary_rows}</tbody></table></section>
<section><h2>Từng ảnh</h2><table><thead><tr><th>Ảnh</th><th>Biến thể</th><th>Đồ thị vô hướng</th><th>Nút khớp</th><th>Loại đúng</th><th>Cạnh đúng</th><th>Hướng đúng</th><th>ms</th></tr></thead><tbody>{detail_rows}</tbody></table></section>
<section><h2>Các cạnh chưa nhận đúng hướng</h2><p>Chưa rõ: đã thấy cạnh nhưng không đủ bằng chứng đầu mũi tên. Ngược: nhận sai chiều. Thiếu cạnh hoặc thiếu nút: lỗi ở bước dựng đồ thị hoặc định vị.</p>
<table><thead><tr><th>Ảnh</th><th>Biến thể</th><th>Cạnh gán nhãn</th><th>Nguyên nhân</th></tr></thead><tbody>{diagnostic_rows}</tbody></table></section>
<p><a href="samples.csv">CSV từng ảnh</a> · <a href="direction_diagnostics.csv">CSV từng cạnh</a> · <a href="report.json">JSON</a></p></body></html>'''
    path = output/'index.html'
    path.write_text(html, encoding='utf-8')
    return path


def write_batch_report(report: dict, output: Path) -> Path:
    """Chỉ liên kết tới báo cáo con đã được tạo thành công."""
    output = Path(output)
    rows = []
    for row in report['results']:
        image = escape(row['image'])
        report_file = Path(row['output'])/'report.html'
        if row['status'] == 'ok' and report_file.is_file() and report_file.parent.parent == output.resolve():
            link = quote(report_file.parent.name) + '/report.html'
            image = f'<a href="{link}">{image}</a>'
        page_status = ('Đã nắn' if row['page_rectified'] is True else
                       'Chưa nắn' if row['page_rectified'] is False else '—')
        blur_status = ('Có thể mờ' if row['possibly_blurred'] is True else
                       '—' if row['possibly_blurred'] == '' else 'Không cảnh báo')
        values = [image, escape('Đã xử lý' if row['status']=='ok' else 'Lỗi'), escape(page_status), escape(blur_status),
                  escape(str(row['node_count'])), escape(str(row['edge_count'])),
                  escape(str(row['diagram_type'])), escape(str(row['processing_ms'])),
                  escape(str(row['total_ms'])), escape(row['error'])]
        rows.append('<tr>' + ''.join(f'<td>{value}</td>' for value in values) + '</tr>')
    html = f'''<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kết quả xử lý hàng loạt</title><style>body{{font:16px system-ui,sans-serif;max-width:1150px;margin:auto;padding:24px;background:#f7f8fa;color:#202633}}
main{{background:white;padding:20px;border-radius:10px;overflow-x:auto}}table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #dde2e8;padding:8px;text-align:left}}
th{{background:#edf2f7}}a{{color:#185ca6}}</style></head><body><main><h1>Xử lý hàng loạt</h1>
<p>{int(report['total'])} ảnh · {int(report['succeeded'])} đã xử lý · {int(report['failed'])} lỗi.
“Đã xử lý” không khẳng định nhận dạng chính xác; cần nhãn chuẩn để đánh giá.</p>
<p>Ngưỡng ảnh: {'Thích nghi' if report.get('adaptive') else 'Otsu'}; nối khe viền: {'Có' if report.get('close_gaps') else 'Không'}.</p>
<p>{int(report.get('pages_not_rectified', 0))} ảnh chụp chưa tìm được mép trang để nắn phối cảnh. Dấu — nghĩa là không dùng chế độ ảnh chụp hoặc ảnh xử lý lỗi.</p>
<p>{int(report.get('possibly_blurred', 0))} ảnh chụp có cảnh báo có thể bị mờ. Đây là chỉ báo dựa trên độ sắc của nét trong ảnh, cần xem ảnh để xác nhận.</p>
<p>Thời gian thuật toán chỉ gồm tiền xử lý và dựng đồ thị; tổng thời gian gồm cả đọc/ghi file.</p>
<table><thead><tr><th>Ảnh / báo cáo</th><th>Trạng thái</th><th>Nắn trang</th><th>Độ nét</th><th>Nút</th><th>Cạnh</th><th>Loại</th><th>Thuật toán ms</th><th>Toàn bộ ms</th><th>Lỗi</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table><p><a href="summary.csv">CSV</a> · <a href="summary.json">JSON</a></p></main></body></html>'''
    path = output/'index.html'
    path.write_text(html, encoding='utf-8')
    return path


def write_evaluation_report(report: dict, output: Path) -> Path:
    """Báo cáo so sánh với nhãn chuẩn, không suy diễn giá trị khi mẫu số bằng 0."""
    output = Path(output)
    summary = report['summary']

    def percent(value):
        return 'Không xác định (mẫu số bằng 0)' if value is None else f'{100 * value:.1f}%'

    metrics = [
        ('Định vị nút — precision', summary['node_precision']),
        ('Định vị nút — recall', summary['node_recall']),
        ('Loại hình đúng trên nút đã ghép', summary['type_accuracy_on_matched']),
        ('Cạnh — precision', summary['edge_precision']),
        ('Cạnh — recall', summary['edge_recall']),
    ]
    if summary.get('multigraph_labeled_images'):
        metrics.extend([
            ('Cạnh riêng lẻ — precision', summary['edge_instance_precision']),
            ('Cạnh riêng lẻ — recall', summary['edge_instance_recall']),
        ])
    if summary.get('direction_labeled_images'):
        metrics.extend([
            ('Đầu mũi tên nhìn thấy — precision', summary['direction_precision']),
            ('Đầu mũi tên nhìn thấy — recall', summary['direction_recall']),
        ])
    if summary.get('topology_inferred_edges'):
        metrics.extend([
            ('Hướng suy luận từ đồ thị — precision', summary['topology_inference_precision']),
            ('Hướng suy luận từ đồ thị — recall', summary['topology_inference_recall']),
        ])
    if summary.get('flow_hypothesis_labeled_images'):
        metrics.extend([
            ('Hướng đi kết hợp — precision', summary['flow_hypothesis_precision']),
            ('Hướng đi kết hợp — recall', summary['flow_hypothesis_recall']),
        ])
    metric_rows = ''.join(f'<tr><th>{escape(name)}</th><td>{percent(value)}</td></tr>' for name, value in metrics)
    direction_summary = (f"<p><strong>Nhãn hướng:</strong> {int(summary['direction_labeled_images'])}/{int(summary['images'])} ảnh; "
                         f"{int(summary['direction_exact_images'])} ảnh khớp hoàn toàn về hướng; "
                         f"{int(summary['direction_correct_edges'])}/{int(summary['direction_expected_edges'])} hướng đúng; "
                         f"{int(summary['direction_wrong_edges'])} hướng nhận sai. "
                         'Cạnh chưa rõ hướng làm giảm recall; hướng đo trên ảnh có directed_edges.</p>') if summary.get('direction_labeled_images') else '<p>Chưa có nhãn hướng; không tính độ chính xác hướng cạnh.</p>'
    if summary.get('topology_inferred_edges'):
        direction_summary += (f"<p><strong>Hướng suy luận từ đồ thị:</strong> "
                              f"{int(summary['topology_inferred_correct'])}/{int(summary['topology_inferred_edges'])} "
                              'hướng khớp nhãn. Đây là suy luận cấu trúc, không phải đầu mũi tên phát hiện từ ảnh.</p>')
    if summary.get('topology_visual_conflicts'):
        direction_summary += (f"<p><strong>Cần kiểm tra:</strong> "
                              f"{int(summary['topology_visual_conflicts'])} cạnh có hướng nhìn thấy "
                              'mâu thuẫn với hướng suy ra từ cấu trúc.</p>')
    if summary.get('flow_hypothesis_labeled_images'):
        direction_summary += (f"<p><strong>Hướng đi kết hợp:</strong> "
                              f"{int(summary['flow_hypothesis_correct_edges'])}/{int(summary['flow_hypothesis_expected_edges'])} "
                              f"hướng khớp nhãn; {int(summary['flow_hypothesis_wrong_edges'])} hướng sai; "
                              f"{int(summary['flow_hypothesis_exact_images'])}/{int(summary['flow_hypothesis_labeled_images'])} "
                              'ảnh khớp toàn bộ. Tính trên ảnh có directed_edges hoặc flow_edges khi bật --infer-topology.</p>')
    if summary.get('multigraph_labeled_images'):
        direction_summary += (f"<p><strong>Cạnh riêng lẻ:</strong> "
                              f"{int(summary['edge_instance_correct'])}/{int(summary['edge_instance_expected'])} cạnh đúng; "
                              f"{int(summary['multigraph_exact_images'])}/{int(summary['multigraph_labeled_images'])} ảnh khớp hoàn toàn. "
                              'Có tính cạnh song song và vòng tự nối.</p>')
    sample_rows = ''.join(
        f"<tr><td>{escape(row['image'])}</td>"
        f"<td>{'Đúng' if row['topology_exact'] else 'Sai'}</td>"
        f"<td>{'Đúng' if row['exact'] else 'Sai'}</td>"
        f"<td>{int(row['matched_nodes'])}/{int(row['expected_nodes'])}</td>"
        f"<td>{int(row['correct_types'])}/{int(row['matched_nodes'])}</td>"
        f"<td>{int(row['correct_edges'])}/{int(row['expected_edges'])}</td>"
        f"<td>{str(row['correct_edge_instances']) + '/' + str(row['expected_edge_instances']) if row['edge_instances_labeled'] else 'Chưa gán nhãn'}</td>"
        f"<td>{str(row['correct_directions']) + '/' + str(row['expected_directions']) if row['direction_labeled'] else 'Chưa gán nhãn'}</td>"
        + (f"<td>{str(row['flow_correct_directions']) + '/' + str(row['flow_expected_directions']) if row.get('flow_expected_directions') is not None else 'Chưa gán nhãn'}</td>"
           if report.get('topology_inference_requested') else '')
        + f"<td>{float(row['processing_ms']):.2f}</td></tr>" for row in report['samples']
    )
    confusion = report['shape_confusion']
    shape_columns = tuple(next(iter(confusion.values())))
    shape_rows = ''.join(
        '<tr><th>' + escape(actual) + '</th>' + ''.join(
            f'<td>{int(confusion[actual][predicted])}</td>' for predicted in shape_columns
        ) + '</tr>' for actual in confusion
    )
    confusion_table = ('<section><h2>Ma trận nhầm lẫn loại ký hiệu</h2>'
                       '<p>Hàng là nhãn đúng, cột là kết quả nhận dạng. '
                       '<code>missed</code> là nút bị bỏ sót; <code>extra</code> là nút phát hiện thừa.</p>'
                       '<table><thead><tr><th>Nhãn đúng / Dự đoán</th>'
                       + ''.join(f'<th>{escape(shape)}</th>' for shape in shape_columns)
                       + f'</tr></thead><tbody>{shape_rows}</tbody></table></section>')
    failed_nodes = ''.join(
        '<tr>' + ''.join(f'<td>{escape(str(value))}</td>' for value in (
            item['image'], item['status'], item['true_id'], item['true_shape'],
            item['true_center'], item['predicted_id'], item['predicted_shape'],
            item['predicted_center'])) + '</tr>'
        for item in report.get('node_diagnostics', []) if item['status'] != 'correct'
    )
    node_failures = (f'<section><h2>Ký hiệu chưa đúng</h2><table><thead><tr>'
                     '<th>Ảnh</th><th>Vấn đề</th><th>ID nhãn</th><th>Loại đúng</th><th>Tâm nhãn</th>'
                     '<th>ID dự đoán</th><th>Loại dự đoán</th><th>Tâm dự đoán</th>'
                     f'</tr></thead><tbody>{failed_nodes}</tbody></table></section>') if failed_nodes else ''
    failed_directions = ''.join(
        f"<tr><td>{escape(item['image'])}</td>"
        f"<td>{int(item['true_source'])} → {int(item['true_target'])}</td>"
        f"<td>{escape(item['status'])}</td></tr>"
        for item in report.get('direction_diagnostics', []) if item['status'] != 'correct'
    )
    direction_failures = (f'<section><h2>Cạnh chưa đúng hướng</h2><table><thead><tr><th>Ảnh</th>'
                          f'<th>Cạnh gán nhãn</th><th>Nguyên nhân</th></tr></thead><tbody>'
                          f'{failed_directions}</tbody></table></section>') if failed_directions else ''
    failed_flow = ''.join(
        f"<tr><td>{escape(item['image'])}</td>"
        f"<td>{'?' if item['true_source'] is None else int(item['true_source'])} → "
        f"{'?' if item['true_target'] is None else int(item['true_target'])}</td>"
        f"<td>{'?' if item['predicted_source'] is None else int(item['predicted_source'])} → "
        f"{'?' if item['predicted_target'] is None else int(item['predicted_target'])}</td>"
        f"<td>{escape(item['status'])}</td></tr>"
        for item in report.get('flow_direction_diagnostics', []) if item['status'] != 'correct'
    )
    flow_failures = (f'<section><h2>Hướng đi kết hợp cần kiểm tra</h2><table><thead><tr><th>Ảnh</th>'
                     f'<th>Cung nhãn</th><th>Cung dự đoán</th><th>Nguyên nhân</th></tr></thead><tbody>'
                     f'{failed_flow}</tbody></table></section>') if failed_flow else ''
    note = escape(report.get('dataset_note', ''))
    html = f'''<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Đánh giá nhận dạng sơ đồ</title><style>
body{{font:16px system-ui,sans-serif;max-width:1100px;margin:auto;padding:24px;background:#f7f8fa;color:#202633}}
section{{background:white;padding:18px;margin:18px 0;border-radius:10px;overflow-x:auto}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #dde2e8;padding:8px;text-align:left}}th{{background:#edf2f7}}
a{{color:#185ca6}}</style></head><body><h1>Đánh giá theo nhãn chuẩn</h1>
<p><strong>{int(summary['topology_exact_graphs'])}/{int(summary['images'])} ảnh khớp cấu trúc nút–cạnh; {int(summary['exact_graphs'])}/{int(summary['images'])} ảnh khớp cả loại ký hiệu.</strong>
{note}</p><p>Ngưỡng ảnh: {'Thích nghi' if report.get('preprocessing_mode')=='adaptive' else 'Otsu'}; nối khe viền: {'Có' if report.get('gap_closing') else 'Không'}.</p><p>Định vị đúng khi tâm nút nằm trong 2% cạnh ngắn của ảnh so với nhãn; cạnh được đối chiếu sau khi ghép nút.
Đồ thị nền được đánh giá vô hướng. Loại hình chỉ tính trên những nút ghép được.</p>{direction_summary}
<section><h2>Chỉ số tổng hợp</h2><table><tbody>{metric_rows}</tbody></table></section>
{confusion_table}
{node_failures}
{direction_failures}
{flow_failures}
<section><h2>Từng ảnh</h2><table><thead><tr><th>Ảnh</th><th>Cấu trúc đồ thị</th><th>Cả loại ký hiệu</th><th>Nút ghép</th><th>Loại đúng</th><th>Cạnh đúng</th><th>Cạnh riêng lẻ</th><th>Hướng nhìn thấy</th>{'<th>Hướng kết hợp</th>' if report.get('topology_inference_requested') else ''}<th>ms</th></tr></thead><tbody>{sample_rows}</tbody></table></section>
<p><a href="samples.csv">CSV từng ảnh</a> · <a href="shape_confusion.csv">CSV ma trận nhầm lẫn</a> · <a href="node_diagnostics.csv">CSV từng ký hiệu</a> · <a href="direction_diagnostics.csv">CSV hướng nhìn thấy</a>{' · <a href="flow_direction_diagnostics.csv">CSV hướng kết hợp</a>' if report.get('topology_inference_requested') else ''} · <a href="report.json">JSON</a></p></body></html>'''
    path = output / 'index.html'
    path.write_text(html, encoding='utf-8')
    return path
