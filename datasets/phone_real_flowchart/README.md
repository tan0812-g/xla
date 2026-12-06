# Ảnh điện thoại thật trên giấy kẻ ngang

`anhthat.jpg` là ảnh người dùng cung cấp, chụp trọn trang có nhiều nhánh, khung nét hở và dòng kẻ xuyên qua sơ đồ. `labels.json` chứa 14 tâm ký hiệu và 14 cạnh vô hướng đánh dấu bằng mắt từ ảnh gốc; tên chữ viết tay và chiều mũi tên chưa được gán nhãn. Đây là bộ kiểm tra thực tế, không phải ảnh tổng hợp.

Chạy lại:

```sh
python3 evaluate.py --labels datasets/phone_real_flowchart/labels.json --photo --uml --output results/anhthat_eval_uml
python3 evaluate.py --labels datasets/phone_real_flowchart/labels.json --photo --uml --open-strokes --output results/anhthat_eval_open
python3 main.py datasets/phone_real_flowchart/anhthat.jpg --photo --uml --output results/anhthat_uml_page
```

Sau sửa phát hiện mép trang, `--photo` nắn được giấy dù viền ngoài có 8 đỉnh do tờ giấy phía sau. Chế độ `--uml` hiện dự đoán 40 ký hiệu, 37 cạnh: ghép 11/14 vị trí theo ngưỡng tâm của bộ đánh giá, đúng loại 1/11 nút ghép và đúng 2/14 cạnh. `--uml --open-strokes` dự đoán 10 ký hiệu nhưng không ghép được vị trí nào theo ngưỡng đó. Cả hai **chưa nhận đúng đồ thị** trên ảnh này. Các dòng kẻ ngang và vùng trống lớn là nguyên nhân chính quan sát được; thử cắt vùng sơ đồ, ngưỡng đậm hơn, xóa hoặc nội suy dòng kẻ chưa cải thiện đủ và chưa được đưa vào pipeline.

`result.json` có `photo_preprocessing.ruled_paper: true` và cảnh báo cần kiểm tra `detected.png`, `connections.png`. Cần thuật toán tách nét bút khỏi dòng kẻ, nhận khung hở đa tỷ lệ và kiểm tra cạnh trên ảnh thật trước khi coi đây là ảnh được hỗ trợ tốt.

Thử nghiệm giảm dòng kẻ theo độ đậm trung vị của từng hàng đã được thêm dưới dạng tùy chọn:

```sh
python3 main.py datasets/phone_real_flowchart/anhthat.jpg --photo --uml --remove-rules --output results/anhthat_rules
python3 evaluate.py --labels datasets/phone_real_flowchart/labels.json --photo --uml --remove-rules --output results/anhthat_eval_rules
```

Trên chính ảnh đã dùng để phát triển chức năng, `results/anhthat_eval_rules/report.json` ghi 9 ký hiệu dự đoán, ghép đúng vị trí 7/14; cả 7 ký hiệu ghép đều đúng loại. Trong 7 cạnh dự đoán có 6 cạnh đúng, tức 6/14 cạnh nhãn. Đây là cải thiện so với bản mặc định về loại và cạnh, nhưng còn thiếu nửa số ký hiệu và hơn nửa số cạnh; **chưa nhận đúng toàn bộ sơ đồ**. Trên ảnh mô phỏng có dòng kẻ, thao tác này từng làm mất một cạnh, vì vậy chỉ dùng khi chủ động thêm `--remove-rules`. Khi `ruled_paper` là false, tùy chọn không thay đổi ảnh. Xem `original.png`, `detected.png` và `connections.png` để kiểm tra trực quan.

Chế độ thử nghiệm kết hợp viền kín và viền hở bổ sung những khung chữ nhật phù hợp trong vùng sơ đồ:

```sh
python3 main.py datasets/phone_real_flowchart/anhthat.jpg --photo --uml --remove-rules --hybrid-strokes --output results/anhthat_hybrid
python3 evaluate.py --labels datasets/phone_real_flowchart/labels.json --photo --uml --remove-rules --hybrid-strokes --output results/anhthat_eval_hybrid
```

Bản kết hợp đầu tiên dự đoán 12 ký hiệu, đúng 9/14 vị trí và loại, đúng 9/14 cạnh; đây là kết quả trước bước dò cặp cạnh đứng. Ảnh này đã được dùng để chọn điều kiện bổ sung khung, vì thế các con số là kiểm tra hồi quy trên ảnh phát triển, không phải độ chính xác trên ảnh mới.
Phép đánh giá vị trí chỉ so tâm trong ngưỡng 2% cạnh ngắn của ảnh đã nắn; một số khung bao dự đoán còn rộng hơn viền thực tế. Cần xem `detected.png` để phát hiện các khung giả và khung bao lệch.

Bản sau đó tìm thêm khung từ cặp cạnh đứng và kiểm tra dây nối bằng nét bút đậm trong khoảng trống giữa các khung. Cùng lệnh `--photo --uml --remove-rules --hybrid-strokes` hiện cho **14/14 tâm và loại ký hiệu, 14/14 cạnh vô hướng**, đúng toàn bộ đồ thị theo `labels.json`; kết quả mới đã ghi đè `results/anhthat_eval_hybrid/report.json`. Bước kiểm tra dây nối chỉ bật khi `--photo` phát hiện giấy kẻ và `--remove-rules` thực sự được áp dụng. Trang PDF số 6 vẫn đúng 10/10 ký hiệu và 9/9 cạnh khi dùng `--uml --hybrid-strokes`.

Đây là **độ khớp trên một ảnh đã dùng để chỉnh thuật toán**, chưa chứng minh nhận dạng tốt với ảnh chụp mới. Nhãn chỉ kiểm tra tâm, loại hình và cặp cạnh vô hướng; chưa kiểm tra hộp bao, chữ viết tay hoặc chiều mũi tên. Kết quả trên ảnh khác cần gán nhãn và đánh giá riêng.
