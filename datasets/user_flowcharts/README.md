# Năm ảnh lưu đồ do người dùng cung cấp

Các ảnh trong thư mục này được sao chép từ thư mục tải xuống để có thể chạy lại cùng một bộ thử. Chúng là ảnh thử nội bộ; nguồn và giấy phép trên Internet chưa được xác minh.

```sh
python3 batch.py datasets/user_flowcharts --uml --output results/user_flowcharts_uml
python3 evaluate.py --labels datasets/user_flowcharts/verified_labels.json --uml --output results/user_flowcharts_verified_eval
python3 batch.py datasets/user_flowcharts --uml --adaptive --output results/user_flowcharts_adaptive_batch
python3 evaluate.py --labels datasets/user_flowcharts/verified_labels.json --uml --adaptive --output results/user_flowcharts_adaptive_eval
python3 main.py datasets/user_flowcharts/images-5.jpeg --uml --adaptive --close-gaps --infer-topology --output results/user_images5_closed
python3 evaluate.py --labels datasets/user_flowcharts/verified_labels.json --only images-5.jpeg --uml --adaptive --close-gaps --infer-topology --output results/user_images5_closed_eval
```

`batch.py` đọc cả WebP. Ảnh đã cắt sát vùng sơ đồ; `--photo` hiện giữ mức sáng gốc khi không tìm thấy trang và nền tương đối đều. Có thể dùng `evaluate.py --photo` để chấm trực tiếp nhãn đặt trên ảnh gốc. Với cấu hình tốt nhất từng ảnh, cả ba ảnh giấy số 3, 4, 5 đều giữ đúng đồ thị vô hướng sau `--photo`.

| Ảnh | Lần chạy `--uml` | Nhận xét |
|---|---|---|
| `images-3.jpeg` | 6 nút, 5 cạnh | Đã gán nhãn: đúng 6/6 loại và 5/5 cạnh. |
| `images-4.jpeg` | 5 nút, 4 cạnh | Đã gán nhãn: ghép 5/6 nút, đúng loại 3/5, đúng 3/5 cạnh. Với `--adaptive` sau sửa viền lồng nhau: ghép 6/6 nút, đúng loại 5/6, đúng 5/5 cạnh. |
| `figure-fig1_Q320.jpg.webp` | 4 nút, 3 cạnh | Ảnh 281×281, sơ đồ bị cắt ở hai bên; chưa gán nhãn. |
| `images-2.png` | 1 nút, 0 cạnh | Đã gán nhãn 10 nút và 11 cạnh. `--adaptive` còn nhận 0 nút; viền nét đứt không khép kín. |
| `images-5.jpeg` | 3 nút, 1 cạnh | Đã gán nhãn 11 nút và 11 cạnh. Với `--adaptive`: ghép 9/11 nút, đúng loại 8/9, đúng 7/11 cạnh. Thêm `--close-gaps`: cấu trúc đồ thị khớp 11/11 nút, 11/11 cạnh; đúng loại 8/11. |

`figure-fig1_Q320.jpg.webp` chưa gán nhãn vì sơ đồ bị cắt ở hai bên. Số nút/cạnh của ảnh đó chỉ là dự đoán, không phải độ chính xác. `--adaptive` cải thiện một số ảnh nhưng có thể kém hơn Otsu ở ảnh nét đứt. `--close-gaps` giúp ảnh số 5 nhưng làm sai nhiều nút/cạnh ở ảnh số 3 và 4, nên chỉ dùng sau khi so sánh báo cáo từng ảnh.

`images-3.jpeg` và `images-5.jpeg` còn có nhãn hướng mũi tên. Ảnh số 3 phát hiện trực tiếp 3/5 hướng đúng, 0 hướng sai; hai hướng còn lại được suy ra đúng từ cấu trúc. Ảnh số 5 phát hiện trực tiếp 8/11 hướng đúng, 1 hướng đảo và 2 hướng chưa rõ; suy luận cấu trúc đúng 6/6 hướng được gán, gồm một hướng mâu thuẫn với đầu mũi tên dự đoán. Hai loại bằng chứng luôn được báo riêng.

Ảnh `images-2.png` có nét đứt rõ ràng. Chế độ `--uml --open-strokes` dò mẫu viền hình học và kiểm tra nét nối trong khoảng giữa các khung, kể cả đường chéo. Bản hiện tại khớp **10/10 ký hiệu đúng loại và 11/11 cạnh** theo ngưỡng tâm 2% cạnh ngắn; xem `results/user_image2_open_strokes_verified/report.json`. Sơ đồ nét đứt tổng hợp khác bố cục trong `datasets/dashed_validation` khớp 5/5 ký hiệu và 4/4 cạnh. Trên cả bốn ảnh người dùng đã gán nhãn, chế độ này ghép 23/33 tâm, đúng 17/32 cạnh. Với ảnh viết tay số 3, 4, 5, hãy dùng các chế độ mặc định hoặc `--adaptive`/`--close-gaps` đã đo riêng vì chúng cho kết quả tốt hơn. Hai sơ đồ nét đứt này chưa chứng minh tổng quát hóa cho ảnh chụp thật khác.

Để kiểm tra riêng phần chuyển sơ đồ thành đồ thị, `images-2_node_hints.json` chứa 10 khung ký hiệu chỉnh tay. Chạy `python3 main.py datasets/user_flowcharts/images-2.png --uml --node-hints datasets/user_flowcharts/images-2_node_hints.json --output results/user_image2_assisted`. Kết quả có đủ 11/11 cạnh vô hướng theo nhãn độc lập, nhưng **không phải kết quả nhận dạng ký hiệu tự động**. Tệp JSON phải có `image`, `size: [rộng, cao]` và danh sách `nodes` với `id`, `shape`, `bbox: [x, y, rộng, cao]`; có thể tạo tương tự cho ảnh mới.
