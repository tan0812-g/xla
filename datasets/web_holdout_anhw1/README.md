# Ảnh kiểm tra mới anhw1.webp

Ghi trước lần chạy đầu: ảnh số 690×419 có 7 ký hiệu: 5 hình chữ nhật và 2 hình thoi. Có 7 cung nhìn thấy: `X[] → i=0 → i<x.length`; từ hình thoi trên đi tới `Return -1` hoặc hình thoi dưới; từ hình thoi dưới đi tới `i++` hoặc `Return i`; `i++` quay lên hình thoi trên. Cung quay lại được ghi hướng `i++ → i<x.length`, dù đường nối chạm cạnh phải hình thoi trên.

File `labels.json` chứa tâm khung ước lượng trực tiếp từ ảnh trước khi chạy thuật toán. Ảnh này chưa tham gia chỉnh mã trước lần chạy đầu. Sau khi xem kết quả, nếu sửa thuật toán trên chính ảnh thì không được gọi các lần chạy sau là kiểm thử độc lập.

## Kết quả

- Lần chạy đầu `results/web_holdout_anhw1_initial`: bốn chế độ hình học (`standard`, `open_strokes`, `ruled_hybrid`, `adaptive_close`) đều phát hiện 7 ký hiệu và 7 cạnh. Đối chiếu nhãn ghi trước cho thấy cả bốn khớp 7/7 nút, đúng loại 7/7, và 7/7 cạnh **vô hướng**. Bộ chọn chưa lấy chế độ nào vì nhiều phương án ngang nhau. Mô hình cục bộ không đọc được WebP trực tiếp trong lần này.
- Sau khi thấy lỗi, đã thêm quy tắc đồng thuận cho ảnh sơ đồ số nền trắng và chuyển WebP tạm sang PNG trước khi gửi mô hình. `results/web_holdout_anhw1_consensus` tự chọn `standard`, đánh giá 7/7 ký hiệu và 7/7 cặp nối. Tuy nhiên giả thuyết luồng chỉ đúng 3/7 cung có hướng theo `evaluation/report.json`; **không** báo nhận diện hướng đã hoàn thành.
- Chạy riêng mô hình trên WebP đã chuyển tạm thành công (`results/web_holdout_anhw1_model_webp`), nhưng tọa độ hộp sai rõ; phép ghép tâm không khớp nút nào. Kết quả hình học được ưu tiên.
- Kết quả tiếp theo `results/web_holdout_anhw1_final`: ghép duy nhất đồ thị mô hình với 7 khung và 7 cặp nối do hình học phát hiện, rồi lấy hướng cung từ mô hình. `directed_proposal_evaluation.json` chấm đúng 7/7 nút, 7/7 loại, 7/7 cặp nối và 7/7 hướng theo nhãn đã ghi trước. Ảnh `directed_proposal.png` cho phép đối chiếu từng mũi tên. Đây vẫn là **đề xuất cần xem thủ công** vì mô hình không đặt đúng hộp và ảnh đã tham gia phát triển quy tắc ghép; 7/7 không phải độ chính xác trên ảnh mới độc lập.

Kết quả sau khi thêm quy tắc đồng thuận vẫn là kiểm tra trên chính ảnh đã dùng sửa bộ chọn. Chỉ phép đối chiếu bốn đầu ra hình học của lần chạy đầu là bằng chứng trước khi sửa.
