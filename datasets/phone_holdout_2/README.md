# Ảnh chụp điện thoại mới: anhtay4.jpg

Ảnh do người dùng cung cấp. `labels.json` được ghi từ ảnh gốc trước khi chạy chương trình, gồm 10 ký hiệu và 10 cung có hướng. Không có chữ trong các ký hiệu. Hai nhánh đi từ hình thoi bên trái tới hai oval ở trên và dưới; dây vòng ở bên phải đi từ hình chữ nhật phải trở lại hình thoi phải.

Chạy lần đầu:

```sh
python3 recognize_auto.py datasets/phone_holdout_2/anhtay4.jpg --labels datasets/phone_holdout_2/labels.json --output results/phone_holdout_2_baseline
```

Kết quả ban đầu chọn mô hình cục bộ: **10/10 tâm nút**, **10/10 loại**, **9/9 cặp cạnh đúng**, nhưng mô hình tạo thêm một cặp cạnh sai. Cụ thể, nó nối hình chữ nhật phải lên hình chữ nhật trên; nét mực cho thấy dây quay lại hình thoi phải. Vì vậy **9/10 cung có hướng** đúng, sơ đồ đầy đủ chưa đúng. Xem `results/phone_holdout_2_baseline/evaluation.json` và `model/symbol_preview.png`.

Sau khi thấy lỗi này, bộ chọn được sửa để chuyển các đồ thị mô hình vi phạm quy tắc lưu đồ cơ bản sang `needs_manual_review`. Đây là sửa theo chính ảnh này, nên không dùng kết quả sau sửa như phép thử độc lập mới. Kết quả ban đầu ở trên vẫn là mốc độc lập của ảnh.

Quy tắc hậu xử lý mới dò một dây ngang nằm dưới hai ký hiệu và sửa cạnh `n8 → n9` thành `n8 → n7` khi thấy dấu hiệu dây vòng. Chạy lại bằng cùng lệnh với `--output results/phone_holdout_2_corrected` cho **10/10 ký hiệu, 9/9 cặp cạnh và 10/10 cung** khớp nhãn. `symbol_graph.json` ghi `return_corrections` và bằng chứng sửa. Kết quả này là **kết quả phát triển trên ảnh đã dùng chỉnh quy tắc**, chưa phải độ chính xác trên ảnh mới khác. `decision.json` vẫn báo `needs_manual_review` vì hình thoi bên trái có ba nhánh ra, vượt quy tắc lưu đồ cơ bản hiện tại.

Sau đó điều kiện sửa được siết lại: phải thấy cả đoạn ngang phía dưới và hai đoạn dọc ở hai đầu dây. Một bài kiểm thử có các nét ngang nhưng thiếu hai đoạn dọc không bị sửa nhầm. Lần chạy `results/phone_holdout_2_verified_loop` vẫn khớp toàn bộ nhãn và `decision.json` lưu `return_corrections` để truy ra cạnh bị đổi.
