# Bản quan sát ảnh điện thoại mới — ghi trước khi chạy thuật toán

Ảnh được đính kèm trong cuộc trò chuyện. Sau đó đã tìm thấy tệp gốc tại `Downloads/anhchup2.jpg` và sao chép vào thư mục này. Bản quan sát 8 nút, 8 cạnh ở dưới được ghi trước khi xem kết quả nhận dạng. `labels.json` bổ sung tọa độ pixel từ ảnh gốc, cũng được ghi trước khi xem kết quả.

## Ký hiệu nhìn thấy

| ID thủ công | Vị trí | Loại dự kiến |
|---|---|---|
| A | Trên cùng, “start” | oval |
| B | Dưới A, “Input value” | rectangle |
| C | Giữa, chỗ chia nhánh | diamond |
| D | Nhánh trái, “Print” | parallelogram hoặc rectangle; viền nghiêng, cần xem ảnh gốc |
| E | Nhánh phải, khối trên | rectangle |
| F | Nhánh phải, khối giữa | rectangle |
| G | Nhánh phải, khối dưới | rectangle |
| H | Dưới cùng, “stop” | oval |

## Đường nối nhìn thấy

`A→B`, `B→C`, `C→D`, `C→E`, `D→H`, `E→F`, `F→G`, `G→H`.

Tổng dự kiến: 8 ký hiệu, 8 cặp cạnh, 8 hướng đi. Loại của D cần xác nhận ở ảnh gốc trước khi chấm độ đúng loại. Chữ và nhãn nhánh chưa được tính. Bản nhãn pixel và báo cáo lần đầu đã được lưu; xem `RESULTS.md`. Sau khi dùng ảnh này để sửa ngưỡng nhận giấy kẻ, ảnh đã trở thành dữ liệu phát triển.
