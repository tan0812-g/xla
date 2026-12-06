# Kiểm tra ảnh viết tay khác

Hai ảnh này do người dùng gửi trước đó. Nhãn tâm, loại hình và cạnh được ghi trước lượt đánh giá đầu tiên. Không có URL và giấy phép nguồn nên chỉ dùng cục bộ để kiểm tra bài tập.

```sh
python3 evaluate.py --labels datasets/handdrawn_validation/labels.json --only lamp_flowchart.jpeg --uml --hybrid-strokes --output results/handdrawn_lamp_check
python3 evaluate.py --labels datasets/handdrawn_validation/labels.json --only loop_flowchart.jpeg --uml --adaptive --close-gaps --output results/handdrawn_loop_development
python3 evaluate.py --labels datasets/handdrawn_validation/labels.json --uml --hybrid-strokes --auto-preprocess --output results/handdrawn_auto
```

`lamp_flowchart.jpeg` là ảnh kiểm tra riêng, chưa dùng chỉnh thuật toán: `--uml` và `--uml --hybrid-strokes` đều đạt 6/6 ký hiệu đúng tâm và loại, 5/5 cạnh vô hướng đúng. `--open-strokes` chỉ đúng 4/6 ký hiệu và 2/5 cạnh trên ảnh này.

`loop_flowchart.jpeg` ban đầu được giữ riêng: `--uml` đúng 2/11 tâm, 2 loại và 1/11 cạnh; `--uml --adaptive --close-gaps` ở **lần thử đầu**, trước sửa bộ phân loại, đúng 11/11 tâm, 8/11 loại và 11/11 cạnh. Sau đó ảnh vòng lặp đã được dùng để sửa phân biệt hình chữ nhật rất dẹt và oval, nên **không còn là tập kiểm tra độc lập**. Kết quả hiện tại với cùng cờ là 11/11 tâm, 10/11 loại và 11/11 cạnh. Hình `ans` bên trái vẽ mơ hồ, gần ký hiệu đầu ra hơn oval chuẩn; nhãn `oval` trong JSON chỉ là quy ước gần đúng. Không sửa nhãn sau khi xem dự đoán để làm đẹp điểm.

Khi chạy ảnh vòng lặp chỉ với `--uml`, `result.json` nay gợi ý thử `--adaptive --close-gaps` vì số ký hiệu ít và đồ thị rời rạc. Đây là gợi ý thử lại, không phải tự động chọn kết quả tốt hơn.

Nếu thêm `--auto-preprocess`, chương trình chỉ thử ngưỡng thích nghi và nối khe hở khi đồ thị Otsu quá rời rạc; chỉ nhận kết quả thử nếu có thêm ít nhất ba nút, cấu trúc liên thông và số cạnh hợp lý. Quyết định không dùng nhãn chuẩn. `results/handdrawn_auto/report.json` ghi ảnh đèn chọn `otsu` (6/6 nút, 5/5 cạnh) và ảnh vòng lặp chọn `adaptive_close_gaps` (11/11 tâm và cạnh, 10/11 loại). Đây vẫn là hai ảnh đã dùng để chọn tiêu chí, không phải phép đo tổng quát. `result.json` ghi `auto_preprocessing` và `preprocessing_mode` thực tế của từng ảnh.

Các số về nút và cạnh ở trên đo tâm ký hiệu, loại hình và cặp cạnh vô hướng. Chữ viết tay và độ khít của hộp bao chưa được chấm.

Sau lượt kiểm tra đồ thị, đã bổ sung nhãn chiều mũi tên nhìn thấy trên hai ảnh và chạy lại. Lúc đầu, ảnh đèn có 5 hướng: bộ dò trực tiếp đúng 3, bỏ 2 và không đảo chiều; ảnh vòng lặp có 11 hướng: đúng 8, bỏ 2 và đảo 1. `--infer-topology` suy luận được một số hướng còn thiếu nhưng báo riêng là suy luận. Vì vậy **đồ thị vô hướng đúng không đồng nghĩa đọc đúng toàn bộ hướng dòng chảy**. Chữ viết tay, nhãn Yes/No và độ khít của hộp bao vẫn chưa được chấm.

Đầu nhọn của hình thoi và chữ viết sát dây có thể trông giống đầu mũi tên trên ảnh nhỏ. Nới vùng dò đơn thuần làm mất thêm hướng đúng. Bộ dò hiện so độ loe của nét bút ngay trước hộp chữ nhật khi có bằng chứng cạnh tranh ở đỉnh hình thoi; bước này chỉ chạy trên ảnh nhỏ. Sau sửa, dò trực tiếp đúng **4/5 hướng ảnh đèn**, **9/11 hướng ảnh vòng lặp**, không đảo chiều ở hai ảnh này. Các cạnh chưa rõ hướng giữ `direction: unknown`; kết quả suy luận ghi riêng trong `inferred_from` và `inferred_to`.
