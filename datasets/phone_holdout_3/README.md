# Hai ảnh điện thoại mới

Ảnh `anht5.jpg` và `anht6.jpg` do người dùng cung cấp. `labels.json` được ghi bằng quan sát ảnh gốc trước khi chạy thuật toán. Ảnh 5 có 7 ký hiệu mực đậm và 7 cung; các hình cực nhạt xuyên giấy không tính. Ảnh 6 có 9 ký hiệu và 11 cung; các điểm hợp dòng chỉ là dây, không tính thành ký hiệu.

## Kết quả lần chạy đầu

- `results/phone_holdout_3_img5_baseline`: bộ chọn dùng mô hình; 0/7 tâm ký hiệu khớp nhãn. Mô hình bám nhầm các hình nhạt xuyên giấy và bỏ qua sơ đồ chính.
- `results/phone_holdout_3_img6_baseline`: bộ chọn dùng `adaptive_close`; 0/9 tâm ký hiệu khớp. 12 ký hiệu dự đoán chủ yếu nằm trên vải đỏ ngoài tờ giấy. Đây là lỗi chọn phương án theo cấu trúc đồ thị dù vị trí sai.
- `results/phone_holdout_3_img6_model_baseline`: thử mô hình riêng sau khi ghi lại kết quả đầu; 8/9 tâm, 5/8 loại trên nút ghép được, 9/11 cặp cạnh và 9/11 cung đúng. Vẫn chưa khớp toàn bộ sơ đồ.

Sau khi thấy lỗi ảnh 6, bộ chọn được thêm kiểm tra màu nền: nếu quá 60% tâm nút hình học nằm trên vùng bão hòa màu cao và ảnh chưa nắn trang, nó chuyển sang mô hình. Lần chạy `results/phone_holdout_3_img6_background_fix` đã chọn mô hình. Đây là **kết quả phát triển**; kết quả lần đầu ở trên là mốc độc lập. Ảnh 5 vẫn là lỗi chưa giải quyết.

Thử cắt riêng vùng sơ đồ đậm của ảnh 5 (`anht5_region.jpg`, tọa độ ảnh gốc x=180..779, y=300..1319) vẫn không đủ: mô hình tìm 6 ký hiệu nhưng đặt tâm lệch đáng kể; OpenCV nét hở chỉ tìm 2 ký hiệu và 0 cạnh. Vì vậy chưa có bằng chứng rằng cắt vùng đơn thuần giải quyết được ảnh này.

Phân tích màu cho thấy trong vùng nét chính có 5.083 điểm ảnh xanh đậm (bão hòa >20, xám <190), còn vùng hình xuyên giấy bên phải có 0 điểm ảnh cùng điều kiện. Bản thử `anht5_ink_only.png` giữ nét xanh trên nền trắng; mô hình đọc được 7 nút và 7 cung, nhưng xếp bốn ký hiệu đầu nằm ngang và **0/7 tâm khớp** nhãn gốc sau khi cộng lại tọa độ vùng cắt. OpenCV trên bản tách màu cũng chỉ tìm 0–2 ký hiệu. Chưa tích hợp phép tách màu này vào lệnh tự động vì số lượng đúng không đồng nghĩa vị trí và đồ thị đúng.

## Bộ dò viền mực xanh

`blue_ink_geometry.py` dùng nét xanh để tìm khung chữ nhật, kể cả khung nét đứt; khớp và kiểm tra viền bầu dục, hình thoi; sau đó truy dây và đường gấp khúc đến nút kết thúc. `recognize_auto.py` chỉ ưu tiên kết quả này khi có ít nhất 5 ký hiệu, đủ cạnh và vượt kiểm tra cấu trúc lưu đồ. Trên ảnh 5: `results/phone_holdout_3_img5_blue_graph`, **7/7 tâm, 7/7 loại, 7/7 cung và hướng** khớp `labels.json`. Ảnh 6 chỉ cho 1 ứng viên hình học nên không chọn bộ dò này. Điểm ảnh 5 là **kết quả phát triển sau khi xem nhãn**, không phải phép đo độc lập. Cần thêm ảnh chụp mới để kiểm tra khả năng tổng quát trước khi kết luận nhận diện ảnh bất kỳ.

Sau khi xem lỗi trên ảnh 6, phần hậu xử lý mô hình được bổ sung kiểm tra viền bầu dục ở vùng có góc trống và truy đường mực gấp hai góc. Lần chạy `results/phone_holdout_3_img6_elbow_fix` khớp **8/9 tâm, 6/8 loại trên các tâm khớp, 10/11 cặp cạnh và 10/11 cung đúng hướng**. Đây là kết quả phát triển, còn ảnh 6 vẫn chưa được nhận dạng hoàn toàn.

Tiếp tục xử lý hộp bắt đầu bị kéo dài bằng vòng tròn nhỏ quan sát được, phân biệt bầu dục nằm ngang theo vùng góc trống và nhận dạng vòng tròn kết thúc rất nhỏ. Lần chạy `results/phone_holdout_3_img6_final_geometry` khớp **9/9 tâm, 9/9 loại, 11/11 cặp cạnh và 11/11 cung đúng hướng** theo nhãn đã ghi trước. Đây là kết quả phát triển trên ảnh 6, không phải phép thử độc lập mới.
