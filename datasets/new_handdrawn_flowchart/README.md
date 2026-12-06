# Lưu đồ viết tay mới trên giấy ô ly

`flowchart.png` do người dùng cung cấp. Trang giấy gần như lấp đầy ảnh, có lưới in mờ, nét bút xanh/tím và đường vòng lặp sát mép dưới. Đây là ảnh thử mới; chưa có nhãn tâm, loại ký hiệu và cạnh đã xác nhận.

Chạy chế độ phù hợp với nét bút và viền hở:

```sh
python3 main.py datasets/new_handdrawn_flowchart/flowchart.png --photo --uml --blue-ink --open-strokes --output results/new_handdrawn_blue_open
```

`--photo` hiện giữ toàn ảnh (`page_rectified: false`), vì bốn góc giấy không hiện đủ. `--blue-ink` tách mực xanh/tím khỏi lưới ô ly nhạt; chỉ dùng khi màu mực và nền tương tự. `--open-strokes` thử tìm hình có viền đứt. Ảnh đánh dấu hiện có 10 ký hiệu và 13 cạnh dự đoán. So với [bản nhãn nháp](labels_draft_preview.png), 10 ký hiệu khớp tâm và loại, và 13 cạnh khớp sau khi ghép ID theo tâm; **đây chưa phải phép đo xác nhận** vì nhãn vẫn là bản nháp. Oval nhập phía trên được đề xuất từ nét mực xanh nhạt, ghi `source: faint_blue_outline` và `outline_score` trong JSON; cần kiểm tra trực quan vì đây là nét đứt. Bốn cạnh của ba hành lang dây vòng có `detection` và `route` trong JSON. `connections.png` vẽ chúng theo đường gấp khúc phát hiện được. Đồ thị có 4 chu trình vô hướng; hướng đi của các cạnh chưa đủ rõ để xác nhận vòng lặp điều khiển. Mở `detected.png` và `connections.png` để đối chiếu.

Để xem **hướng đi giả thuyết**, thêm `--infer-topology` vào lệnh trên và đổi `--output` thành `results/new_handdrawn_blue_inferred`. Ảnh `directed_connections.png` dùng mũi tên xanh lá cho 4 cạnh có đầu mũi tên đọc từ ảnh, màu cam cho 9 cạnh suy theo bố cục và dây vòng. `flow_edges.csv` liệt kê từng hướng và nguồn bằng chứng; `flow_adjacency.csv`, `inferred_directions.graphml` và `result.json` chứa hướng từ nút 0 đến nút kết thúc 3, gồm 3 chu trình có hướng. Trong JSON, `flow_from`/`flow_to` là hướng dùng để đọc lưu đồ; `direction` vẫn là `unknown` ở các cạnh chưa thấy đầu mũi tên. `flow_hypothesis.status = passes_simple_rules` chỉ cho biết giả thuyết phù hợp các quy tắc lưu đồ cơ bản, không xác nhận đúng với ý người vẽ.

Chế độ ảnh xám có thể nhầm lưới ô ly thành ký hiệu. Bước tìm trang trước đây cũng chọn nhầm một tứ giác nằm giữa trang và cắt mất nội dung; lỗi chọn trang đã được sửa. `labels_draft.json` giữ `labeled: false` vì các cạnh và hướng chỉ là phỏng đoán. Để đo độ chính xác của ảnh này, cần rà soát nhãn cạnh và hướng rồi chạy `evaluate.py` với cùng `--photo --uml --blue-ink --open-strokes`.
