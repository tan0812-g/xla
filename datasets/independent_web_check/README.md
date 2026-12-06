# Phép thử ảnh mới từ web

`flowchart1.jpg`: [Wikimedia Commons, Flowchart1.jpg](https://commons.wikimedia.org/wiki/File:Flowchart1.jpg), tác giả Joyce007, giấy phép CC BY-SA 3.0. Ảnh gốc 1104×785, tải qua Wikimedia Commons Special:Redirect/file. Không chỉnh sửa ảnh.

Nhãn `labels.json` được ghi từ ảnh gốc trước khi chạy thuật toán. Bốn hộp xanh là các ký hiệu chính, chữ bên phải chỉ là chú giải. Đường vòng từ hộp “output” trở lại hộp “16 programs” được ghi dưới dạng cung thứ hai, ngược chiều cạnh cùng cặp đỉnh.

Đây là **sơ đồ số hóa**, không phải ảnh chụp giấy; dùng để kiểm tra khả năng chọn chế độ tự động với ảnh ngoài dự án. Chưa kiểm tra khả năng tổng quát trên ảnh điện thoại độc lập.

## Kết quả lần chạy đầu, sau khi đã ghi nhãn

Lệnh: `python3 recognize_auto.py datasets/independent_web_check/flowchart1.jpg --output results/independent_web_check`

- Bộ chọn đã dùng mô hình cục bộ: 6 nút, 6 cung, trong khi ảnh có 4 ký hiệu chính, 3 cặp cạnh và 4 cung có hướng.
- Với ngưỡng ghép tâm 16 pixel, mô hình khớp **0/4** nút, **0/3** cặp cạnh và **0/4** cung. Mô hình đã lấy hai cụm chú giải làm nút và đặt sai vị trí các hộp.
- `adaptive_close` của OpenCV tìm đúng tâm và loại của **4/4** ký hiệu, cùng **3/3** cặp cạnh, nhưng có thêm 2 ký hiệu giả (mũi tên/văn bản) và thiếu cung vòng ngược. Vì thế kết quả đầy đủ vẫn sai.

Sau khi thấy lỗi, bộ chọn được bổ sung trạng thái `needs_manual_review` nếu ít nhất nửa số nút mô hình có loại `unknown`. Lần chạy lại tại `results/independent_web_check_v2` đã báo trạng thái này (6/6 loại `unknown`). Đây là sửa kiểm tra chất lượng theo ảnh phát triển; kết quả chạy lại không còn là phép đo độc lập. Ảnh này **không chứng minh** nhận dạng ảnh chụp giấy mới đã đạt yêu cầu.

Bộ chọn còn đối chiếu tâm hộp mô hình với các khung lớn khi ít nhất hai chế độ OpenCV tìm thấy các khung giống nhau. Trên ảnh này, 4/4 khung OpenCV có cùng vị trí giữa các chế độ, nhưng **0/4** tâm hộp mô hình khớp. Trên ảnh điện thoại `anhchup2.jpg`, phép kiểm tra này trả `unverified` vì không có hai chế độ OpenCV đủ ổn định; nó không phủ định kết quả mô hình trên ảnh đó.
