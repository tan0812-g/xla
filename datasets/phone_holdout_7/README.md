# Kiểm tra anht11.jpg

Ảnh gốc 2560×1920 có 9 ký hiệu (2 oval, 6 chữ nhật, 1 hình thoi) và 9 cung có hướng. `labels.json` được ghi từ ảnh gốc trước lần chạy đầu. Nhánh `Yes` đi từ `Milk?` lên rồi rẽ ngang tới `Add milk`; nhánh `No` đi thẳng tới `Serve`.

- Lần đầu `results/phone_holdout_7_anht11_model_baseline`: mô hình tìm đúng 9 ký hiệu và 9 cung, nhưng bước kiểm tra nét mực xóa nhầm nhánh gấp góc `Milk? → Add milk`. Đầu ra chọn còn 8/9 cung.
- Đã sửa bước kiểm tra cung dài: trước khi nghi ngờ cung từ hình thoi tới khối ở phía trên, kiểm tra nét mực dọc và ngang tạo thành một đường gấp góc trên ảnh gốc. Kiểm tra hồi quy với ảnh `anht9`, `anht10` và bộ `test_recognize_auto` vẫn đạt.
- Chạy lại `results/phone_holdout_7_anht11_fixed`: 9/9 tâm ký hiệu, 9/9 loại, 9/9 cặp nối và 9/9 hướng theo nhãn. Xem `model/symbol_preview.png`, `model/symbol_graph.json`, `evaluation.json` và `decision.json`.

Kết quả sau sửa là phép kiểm tra hồi quy trên chính ảnh đã dùng sửa thuật toán, không phải bằng chứng độ chính xác trên ảnh độc lập khác. Chữ viết tay và nhãn nhánh chưa được chấm riêng.
