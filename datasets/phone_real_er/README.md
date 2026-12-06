# Ảnh ER chụp bằng điện thoại

`IMG_3261.jpg` do người dùng cung cấp. Đây là sơ đồ thực thể–liên kết trên giấy, nội dung bị xoay ngang trong ảnh, mép trên của giấy chạm biên ảnh và nền gồm bàn phím cùng mặt bàn.

```sh
python3 main.py datasets/phone_real_er/IMG_3261.jpg --photo --er --output results/IMG_3261_er_photo
```

Lần chạy đầu: `photo_preprocessing.page_rectified` là `false`; chương trình dự đoán 29 ký hiệu và 30 cạnh. **Đây chỉ là số lượng dự đoán, chưa phải số lượng đúng.** Ảnh chưa có nhãn xác nhận, vì thế không tính precision/recall hoặc tuyên bố nhận đúng sơ đồ. Xem `page_selection.png` và `detected.png` trong thư mục kết quả.

Vì giấy chạm mép ảnh nên không đủ bốn góc để nắn phối cảnh tự động. Có thể xoay 270° theo chiều kim đồng hồ rồi cắt vùng chứa sơ đồ (tọa độ được đo **sau khi xoay**):

```sh
python3 main.py datasets/phone_real_er/IMG_3261.jpg --photo --er --rotate 270 --crop 45 400 1325 640 --adaptive --close-gaps --output results/IMG_3261_er_oriented
```

Ở lần thử hiện tại ảnh có 29 vùng ứng viên gồm 3 hình thoi, 5 hình chữ nhật và 21 oval; phần bàn phím đã được loại khỏi vùng xử lý. Chế độ thường vẫn tạo nhiều cạnh giả. Đây vẫn là **dự đoán chưa được xác nhận**: một oval ở mép trái bị ngón tay che và một số cạnh còn mơ hồ. `raw_input.png` giữ ảnh gốc, `page_selection.png` biểu diễn ảnh đã xoay và cắt; `photo_preprocessing.input_rotation_degrees` và `input_crop` ghi phép biến đổi. `page_rectified: false` là đúng vì không có đủ mép giấy để nắn phối cảnh.

Với ER cơ bản không có thuộc tính phức hợp hoặc thuộc tính gắn vào quan hệ, có thể thử lọc cạnh theo vai trò hình:

```sh
python3 main.py datasets/phone_real_er/IMG_3261.jpg --photo --er --er-basic-structure --rotate 270 --crop 45 400 1325 640 --adaptive --close-gaps --output results/IMG_3261_er_basic
```

Lệnh này giữ 29 nút, lọc 18 cạnh và còn 30 cạnh dự đoán. `result.json` ghi danh sách `er_rejected_edges` để kiểm tra; `summary.er_attribute_review_ids` chỉ ra các oval vẫn nối tới hơn một thực thể. Nếu sơ đồ có thuộc tính nối vào thuộc tính khác hoặc vào quan hệ, **không bật** tùy chọn này. Chưa có nhãn cạnh được xác nhận để khẳng định 30 cạnh còn lại đều đúng.

`IMG_3261_labels_draft.json` và `IMG_3261_labels_draft.png` là bản rà soát thủ công ban đầu: 30 ký hiệu và 29 cạnh dự kiến. Trường `labeled` vẫn là `false` vì các đường nối gần ba oval bên dưới vùng “thuê tranh” còn khó phân biệt. So sánh **chẩn đoán nội bộ** với bản nháp này cho thấy 29/30 tâm và loại ký hiệu khớp, 27/29 cạnh dự kiến có trong 30 cạnh dự đoán; đây không phải độ chính xác đã xác nhận.

Việc tiếp theo: gán nhãn tâm, loại và cạnh của chính ảnh này rồi đánh giá riêng ER. Nhãn có thể đặt trên ảnh gốc; `evaluate.py` nhận cùng `--rotate 270 --crop 45 400 1325 640` và tự đổi tọa độ. Cần tiếp tục cải thiện hình viết tay hở và tách nét nối khỏi viền. Sơ đồ ER được chấm riêng với lưu đồ khối.
