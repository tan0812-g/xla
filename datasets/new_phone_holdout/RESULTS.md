# Ảnh điện thoại mới: kết quả lần đầu và giới hạn

## Kiểm tra hồi quy mới nhất

Sau khi đối chiếu lại khối `Print` ở nhánh trái, đã bổ sung phép kiểm tra hai cạnh bên nghiêng để phân loại hình bình hành trước khi xét viền bầu dục. Lần chạy đầy đủ ở `results/auto_labeled_new_phone_shape_fixed` ghép 8/8 nút, đúng loại 8/8, đúng 8/8 cung và 8/8 hướng theo `labels.json`. Đây là kết quả trên ảnh đã tham gia phát triển thuật toán; chữ viết tay trong các khối chưa được chấm.

Nguồn: `Downloads/anhchup2.jpg`, sao chép thành `anhchup2.jpg` trong thư mục này. Bản quan sát 8 ký hiệu, 8 đường nối được ghi trong `visual_reference.md` **trước khi chạy thuật toán**. Tâm trong `labels.json` được ước lượng bằng mắt theo ảnh gốc; ngưỡng ghép tâm 2% cạnh ngắn khá chặt, nên chỉ số ghép nút cần xem cùng ảnh đánh dấu. Loại khối “Print” ở nhánh trái còn mơ hồ giữa chữ nhật nghiêng và hình bình hành.

## Lần đầu trên ảnh nguyên vẹn

Lệnh `python3 try_new_image.py datasets/new_phone_holdout/anhchup2.jpg --output results/new_phone_holdout_trials` đã thử sáu chế độ; không chế độ nào được chọn để xem trước. Chế độ UML chuẩn tạo 23 nút và 24 cạnh; bộ đánh giá so với nhãn ghi 6/8 tâm ghép, 1/6 loại đúng trên nút ghép, 3/8 cạnh đúng và 0/8 cung luồng đúng. Báo cáo: `results/new_phone_holdout_baseline/index.html`. Hệ thống không tìm đủ viền trang để nắn phối cảnh.

## Thử cắt vùng sơ đồ

Vùng cắt `[500,530,700,850]` trên ảnh gốc giảm bớt nền trống và cho thấy dòng kẻ nghiêng khoảng 4°. Sau khi mở ngưỡng nhận giấy kẻ từ 3° lên 8°, bộ lọc được kích hoạt nhưng vẫn còn dòng kẻ cắt qua nét vẽ. Chế độ `--photo --crop 500 530 700 850 --uml --open-strokes --remove-rules --infer-topology` cho 10 nút, 4 cạnh; phép ghép tâm với nhãn được 4/8, loại đúng 3/4, nhưng 0/8 cạnh và 0/8 cung luồng. Báo cáo: `results/new_phone_holdout_cropped_eval/index.html`.

Ảnh và báo cáo này nay là **dữ liệu phát triển**, vì đã được dùng để mở rộng góc nhận giấy kẻ. Chưa thể coi kết quả trên ảnh này là đo độc lập cho phiên bản tiếp theo. Bản `cropped_node_hints.json` chỉ dùng chẩn đoán riêng phần dựng đồ thị; kết quả từ khung nút vẽ tay không phải nhận dạng tự động.

Vấn đề chính còn lại trên ảnh này: xóa dòng kẻ nghiêng mà không làm đứt viền ký hiệu và dây nối, nhận đúng hình thoi nhỏ, và phân biệt khối thật với đoạn dây/chữ nằm trên dòng kẻ. Không báo là đã nhận đúng 8/8 khi các phép chấm hiện chưa đạt.

## Thử loại dòng kẻ bằng phép hình thái

Đã thử xoay vùng cắt theo góc Hough khoảng −4°, lấy các đoạn ngang dài bằng phép mở hình thái, xóa chúng bằng nội suy ảnh và chạy lại bộ dò. Một cấu hình thích nghi cho đúng **số lượng 8 ô**, nhưng đối chiếu `detected.png` cho thấy oval bắt đầu bị bỏ sót, hộp kết thúc bị gọi là chữ nhật, một dòng kẻ thành ô giả và khối bên phải phía dưới bị bỏ sót. Cấu hình đó chỉ cho 7 cạnh dự đoán; số lượng ô đúng tình cờ không chứng minh nhận dạng đúng. Không đưa phép xóa này vào pipeline chính vì nó làm đứt các viền và dây nối đi qua dòng kẻ.

Đối chiếu từng ứng viên với cùng 8 nút/8 cạnh gán nhãn: cấu hình xoay rồi xóa dòng kẻ tốt nhất chỉ ghép 6/8 tâm, đúng 3/6 loại và 5/8 cạnh; các cách giữ lại nét đậm hoặc tách theo chênh màu mực cho 0–3/8 tâm và 0–1/8 cạnh. Các phép thử này được giữ trong thư mục `results/new_phone_rule_*` và `results/new_phone_color_*` để kiểm tra, không được đưa vào pipeline sản phẩm. Đây là giới hạn thực nghiệm của cách dò viền hiện tại trên ảnh này, không phải vấn đề chỉ cần tăng một ngưỡng là xong.

## Chế độ mô hình cục bộ (tùy chọn)

Mô hình [Tadpole 0.8B](https://github.com/GhoshSrinjoy/Diagram-OCR) được thử riêng bằng `vlm_recognize.py`, không thay đường xử lý OpenCV. Trên **ảnh gốc** với yêu cầu hộp, mô hình tạo 9 nút/9 cung: 8 hộp trùng 8 ký hiệu nhìn thấy và một nút `merge` nằm trên dây, không có viền hình. Bộ kiểm tra viền chỉ bỏ `merge` khi hộp không có vùng kín, có ít nhất hai cạnh vào và một cạnh ra; các cung vào được nối tới nút kế tiếp. DGM thô và đồ thị thô vẫn được giữ trong báo cáo.

Đồ thị ký hiệu sau bước này khớp nhãn: **8/8 tâm, 7/8 loại, 8/8 cặp cạnh và 8/8 cung luồng**. Khối “Print” nghiêng ở nhánh trái được mô hình gọi là chữ nhật, trong nhãn ghi hình bình hành; nhiều chữ khác do mô hình đọc sai. Xem `results/new_phone_holdout_vlm_full_boxes/symbol_preview.png`, `symbol_graph.json` và `evaluation.json`. Đây là ảnh đã dùng chọn quy tắc bỏ `merge`; điểm số chỉ là kiểm tra hồi quy, **chưa chứng minh ảnh điện thoại mới khác sẽ đạt tương tự**. Kết quả hộp của mô hình trên bản cắt còn bỏ sót `stop`, nên khi thử ảnh khác phải mở ảnh đánh dấu và so sánh với ảnh gốc.

```sh
python3 vlm_recognize.py datasets/new_phone_holdout/anhchup2.jpg --boxes --labels datasets/new_phone_holdout/labels.json --output results/new_phone_holdout_vlm_full_boxes
```

### Kiểm tra chéo trên ảnh chưa dùng chọn quy tắc bỏ `merge`

Chạy cùng `--boxes --labels` trên ba ảnh có nhãn khác. Các số dưới đây là kết quả thực tế của chế độ mô hình, không suy từ số lượng nút:

| Ảnh | Nút ghép / nhãn | Loại đúng / nút ghép | Cạnh đúng / nhãn |
|---|---:|---:|---:|
| `handwritten_grid.png` | 4/5 | 3/4 | 3/4 |
| `dashed_phone_validation/raw/clear.png` | 4/5 | 4/4 | 3/4 |
| `phone_real_flowchart/anhthat.jpg` | 13/14 | 10/13 | 9/14 |

Báo cáo tương ứng ở `results/vlm_check_handwritten_grid`, `results/vlm_check_phone_clear` và `results/vlm_check_phone_real`. Ảnh giấy ô ly cũ có 4/5 cung luồng đúng; hai ảnh còn lại chưa có nhãn `flow_edges` để chấm toàn bộ hướng. Những ảnh này chưa dùng để chọn quy tắc bỏ `merge`, nhưng từng được dùng phát triển pipeline OpenCV. Kết quả cho thấy mô hình tùy chọn có ích trên ảnh cụ thể ở trên nhưng **chưa đạt ổn định trên ảnh mới nói chung**.

Lệnh `recognize_auto.py` dùng phép so sánh hình học trước và chỉ gọi mô hình khi không có chế độ hình học nổi bật. Trên bốn ảnh đã thử, kết quả lưu tại `results/auto_check_phone_clear`, `results/auto_check_handwritten_grid`, `results/auto_check_phone_real` và `results/auto_check_new_phone`; lần lượt chọn `open_strokes`, `blue_ink_strong`, `ruled_hybrid` và mô hình. Mọi lựa chọn đều mang trạng thái `candidate_review` vì tiêu chí cấu trúc không thay thế việc đối chiếu nhãn trên ảnh mới độc lập.
