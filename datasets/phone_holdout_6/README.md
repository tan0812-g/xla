# anht10: ghi nhận trước khi chạy thuật toán

Ảnh chụp trang vở kẻ ngang có 11 ký hiệu: bầu dục bắt đầu, hai hộp `Read A` và `Read B`, một hình thoi `A > B?`, hai hộp phép tính `C = A - B` và `C = A + B`, một bầu dục hợp nhánh ở giữa, hộp `Read D`, hình thoi `C = D?`, hộp `Print`, bầu dục kết thúc.

Các cung nhìn thấy: bắt đầu → Read A; Read B → A > B?; A > B? → C = A - B và C = A + B; hai hộp phép tính → bầu dục giữa; bầu dục giữa → Read D; Read D → C = D?; C = D? → Print và kết thúc; Print → kết thúc. Tổng cộng 11 cung theo cách coi bầu dục giữa là nút thật. Khoảng trống giữa `Read A` và `Read B` **không có nét nối rõ**, nên chưa gán cung này. Nhãn bên cạnh dây và chữ trong khung có thể được đọc sai; đánh giá chính tập nút/cung, không lấy OCR làm chuẩn.

Ảnh này chưa dùng để chỉnh bộ nhận diện trước lần chạy đầu. Nếu kết quả khác, ghi lại lỗi rồi mới phát triển thuật toán; không sửa nhãn gốc để khớp máy.

## Đính chính phép đếm sau lần chạy đầu

Danh sách cung ghi trước lần chạy đầu có **11** cung; lúc ghi lần đầu đã cộng nhầm thành 10. Đã sửa con số trong đoạn trên, giữ nguyên danh sách và nhận xét về khoảng trống giữa `Read A` và `Read B`.

## Lần chạy đầu

`results/phone_holdout_6_anht10_initial` dùng mô hình cục bộ, tìm 11 khung nhưng xuất 13 cung. Hai cung thừa nhìn thấy rõ là `n2→n3` qua khoảng trống và `n11→n11` tự vòng không có dây. `n7`, `n11` là bầu dục thật nhưng bị phân loại hình thoi. Do đó lần chạy đầu chưa đạt, và ảnh này từ đây được dùng để sửa thuật toán, không còn là holdout độc lập cho các lần chạy sau.

## Sau khi sửa thuật toán

Đã thêm kiểm tra cung ngắn giữa hai hộp thẳng hàng bằng mặt nạ nét đậm, kiểm tra cung tự vòng khi không có tuyến dây, và nhận bầu dục có viền kín ở nút hợp nhánh. Bản đề xuất tự động có 11 khung, 11 cung đúng với danh sách quan sát phía trên; bản mô hình thô vẫn có 13 cung và được giữ riêng. Số liệu 11/11 ở đây là kết quả **sau khi xem ảnh và sửa thuật toán trên chính ảnh này**, không phải độ chính xác độc lập trên một ảnh mới khác.

Lần chạy đầy đủ `results/phone_holdout_6_anht10_final` đặt `model/edge_proposal.json` và `model/edge_proposal.png` làm kết quả/ảnh xem trước chính. `model/result.json` và `model/symbol_graph.json` vẫn giữ giả thuyết thô để đối chiếu. `decision.json` đánh dấu `needs_manual_review` vì quy tắc ngưỡng nét đậm có thể bỏ nhầm dây mảnh trên ảnh khác.
