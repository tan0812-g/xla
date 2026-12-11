# Đề 41 — Nhận dạng sơ đồ đơn giản dựa trên đồ thị

## 1. Chạy chương trình

Mở Terminal tại thư mục dự án. Python 3 và Tkinter cần có sẵn.

```sh
python3 -m pip install -r requirements.txt
python3 gui.py
```

Mã nguồn, bộ ảnh kiểm thử, báo cáo chính `Bao_cao_De_41_4_phan.docx`, tài liệu công thức `Giai_thich_cong_thuc_De_41.docx` và `Bao_cao_tong_hop_anh_nhan_dang_dung.docx` nằm trong Git. Báo cáo tổng hợp gồm ảnh gốc, ảnh kết quả và chỉ số của từng ảnh đã khớp nhãn; chạy `python3 create_verified_images_report.py` để tạo lại từ các kết quả đã lưu. Chạy `python3 create_formula_guide.py` để tạo tài liệu ôn tập và bổ sung phụ lục công thức vào báo cáo chính. Các kết quả chạy trong `results/` và những báo cáo Word khác (`*.docx`) được tạo trên máy, không đưa vào repository. Có thể chạy `python3 update_report_algorithm.py` để bổ sung lại phần công nghệ và thuật toán vào một bản báo cáo chính chưa có các mục đó. Cài các thư viện từ `requirements.txt` rồi chạy lại các lệnh bên dưới để tạo kết quả nhận dạng mới.

- **Chọn ảnh → Nhận dạng ảnh mới**: thử các cách xử lý, dùng mô hình cục bộ khi cần, rồi xem ảnh đề xuất và trạng thái cần kiểm tra. Tab “Ảnh nhị phân” hiển thị đúng ảnh của phương án hình học được chọn; khi dùng mô hình hoặc phương án màu, tab hiển thị ảnh thử OpenCV tham khảo và ghi rõ nguồn. Có thể bỏ chọn “Dùng mô hình khi cần” để chỉ dùng bộ dò hình học. Mở báo cáo để so sánh các cách xử lý.
  Các tab đều chọn được; khi phương án hiện tại không tạo ảnh Ký hiệu, Đường nối, Đồ thị hoặc Ma trận kề, tab sẽ giải thích thay vì để trống. Nền xám của tab chưa chọn là kiểu hiển thị thông thường trên macOS.
- **Sơ đồ cơ bản**: chạy bộ dò đơn giản và xem ký hiệu, đường nối, đồ thị, ảnh nhị phân cùng ma trận kề.
- **Ảnh mẫu → Nhận dạng**: chọn ngay sơ đồ tuyến tính, phân nhánh, điều kiện hoặc ký hiệu rời nhau có sẵn trong danh sách.
- **Mở báo cáo**: sau khi nhận dạng, mở trang HTML chứa ảnh, danh sách nút và cạnh trong trình duyệt.
- **Thư mục cơ bản**: chạy bộ dò đơn giản với các ảnh trong thư mục đã chọn; nhấp đúp một dòng kết quả để xem ảnh. Không quét thư mục con.
- Sau khi xử lý thư mục, bấm **Mở báo cáo** để xem trang tổng hợp và mở từng báo cáo ảnh (`index.html`).
- **Thực nghiệm ảnh mẫu**: chạy 28 trường hợp từ bốn ảnh phát triển, xem bảng kết quả và đường dẫn CSV.
- Sau thực nghiệm, bấm **Mở báo cáo** để xem trang tổng hợp theo tình huống và từng ảnh (`index.html`).
- **Đánh giá nhãn**: chọn `labels.json` của bộ ảnh riêng, xem bảng đúng/sai và mở báo cáo chỉ số tổng hợp.

Các lượt chạy bằng giao diện có thư mục kết quả riêng. Khi xử lý lỗi, thông báo lỗi được hiển thị; “đã xử lý” không đồng nghĩa nhận dạng chính xác.

## 2. Chạy bằng Terminal

### Ví dụ ảnh số có nhiều nhánh hồi tiếp

Với ảnh số nền sáng có khối tô màu liền, chương trình có thể nhận dạng vùng màu trước rồi lần theo nét dây. Trên `datasets/digital_filled_junction/anhw6.png`, đồ thị khớp 6 ký hiệu và 8 cung khi quy hai nhánh dùng chung đường dây về các cặp khối. Các cung qua điểm nhập nhánh được đánh dấu là hướng suy ra.

Khi chế độ ảnh số chưa nối được đồ thị, chương trình có thể thử dò các đường thẳng qua khoảng trống do chữ trên cạnh. Trên `datasets/digital_labeled_arrows/anhw5.webp`, kết quả khớp 12 ký hiệu, 12 cặp nối và 13 mũi tên, gồm hai đường riêng có hướng ngược nhau giữa cùng hai khối. Kết quả JSON giữ nhóm hình chữ nhật và ghi thuộc tính `outline` khi thấy viền bo góc. Bộ kiểm tra cấu trúc chấp nhận khối bo góc ở đầu hoặc cuối luồng làm ký hiệu bắt đầu hoặc kết thúc.

Ảnh số nền trắng nhỏ được phóng to khi dò ký hiệu. Các đường gấp khúc được vẽ theo nét có trên ảnh. Khi chấm bằng nhãn đối chiếu từ ảnh gốc, `datasets/digital_small/anhw4.png` khớp 10 ký hiệu, 10 cặp nối và 10 hướng đi. Khối đóng chốt ở cuối ảnh không có đường ra nên báo cáo vẫn cảnh báo về cấu trúc lưu đồ. Đây là ảnh dùng để sửa thuật toán.

```sh
python3 recognize_auto.py datasets/web_holdout_anhw2/anhw2.webp --labels datasets/web_holdout_anhw2/labels.json
```

Chế độ `digital_adaptive` giữ nguyên ảnh nền trắng, gộp ba vùng contour của ký hiệu “Chạy chương trình” thành một khối và ghi riêng các nhánh quay qua thanh nối phía dưới. Ảnh `anhw2.webp` sau khi dùng để sửa thuật toán khớp nhãn phát triển 15/15 ký hiệu, 22/22 cặp nối và 22/22 cung giả thuyết. Đây là kiểm tra hồi quy trên ảnh đã dùng sửa, không phải tỷ lệ đúng trên ảnh mới độc lập.

### Mô hình đọc sơ đồ cục bộ, tùy chọn cho ảnh khó

Lệnh gộp để thử **ảnh mới**:

```sh
python3 recognize_auto.py "/duong/dan/anh.jpg"
```

Khi đã gán nhãn thủ công cho ảnh mới, chấm ngay phương án được chọn:

```sh
python3 recognize_auto.py "/duong/dan/anh.jpg" --labels "/duong/dan/labels.json"
```

Mở `evaluation/report.json` nếu chương trình chọn OpenCV, hoặc `evaluation.json` nếu chọn mô hình. `decision.json` ghi đường dẫn và số liệu đánh giá. Chỉ dùng nhãn đã kiểm tra từ ảnh gốc; kết quả trên ảnh từng dùng chỉnh thuật toán không phải phép thử độc lập.

Lệnh tạo thư mục kết quả riêng, thử các chế độ hình học, gồm chế độ ảnh số nền trắng khi phù hợp, rồi dùng mô hình cục bộ nếu chưa có ứng viên đủ cấu trúc. Mở `index.html` để xem hộp và cung; `decision.json` ghi đường xử lý đã chọn. `--no-model` vẫn chạy các bộ dò hình học. Trên `anht5.jpg`, bộ dò mực xanh tìm 7 ký hiệu và 7 cung; kết quả này đã được phát triển bằng chính ảnh đó nên **chưa chứng minh độ chính xác trên ảnh mới độc lập**. Trên `anht6.jpg`, bộ dò chỉ tìm một ký hiệu và chương trình tiếp tục dùng mô hình. Cần gán nhãn ảnh độc lập mới để đo độ chính xác tổng quát.

Với ảnh giấy kẻ mà OpenCV nhận sai, có thể thử mô hình [Tadpole 0.8B](https://github.com/GhoshSrinjoy/Diagram-OCR) qua `vlm_recognize.py`. Cần cài `llama.cpp` có `llama-mtmd-cli` (trên macOS: `brew install llama.cpp`). Lần chạy đầu tải cặp tệp mô hình khoảng 0,73 GB vào bộ nhớ đệm; mô hình chạy cục bộ. Chế độ này tách biệt với `main.py` và không tự sửa kết quả OpenCV.

```sh
python3 vlm_recognize.py "/duong/dan/anh.jpg" --boxes --output results/thu_mo_hinh
```

Mở `symbol_preview.png` để kiểm tra hộp ký hiệu, `model_output.dgm` để xem đầu ra thô, `symbol_graph.json` và `symbol_graph.graphml` để xem đồ thị sau kiểm tra điểm nhập nhánh không có viền. Đường nối màu xanh trong ảnh chỉ minh họa cặp nút, không bám theo nét bút. Chữ mô hình đọc và hộp tọa độ có thể sai. Nếu đã có `labels.json` ghi **trước khi chạy**, thêm `--labels đường_dẫn/labels.json` để tạo `evaluation.json`. [Ảnh điện thoại mới](datasets/new_phone_holdout/RESULTS.md) cho 8/8 nút đúng vị trí, 8/8 cung đúng nhưng 7/8 loại trên chính ảnh đã dùng chọn quy tắc bỏ nút ảo; chưa thể dùng số đó để khẳng định độ đúng trên ảnh khác.

Kiểm tra chéo trên ba ảnh có nhãn khác cho 4/5, 4/5 và 13/14 nút ghép; cạnh đúng lần lượt 3/4, 3/4 và 9/14. Xem bảng và giới hạn ở [kết quả ảnh điện thoại mới](datasets/new_phone_holdout/RESULTS.md). Giữ mô hình là lựa chọn thử nghiệm, luôn xem `symbol_preview.png` trước khi tin vào đồ thị hoặc chữ đọc được.

### Thử ảnh khác ngay

Đặt ảnh JPEG, PNG hoặc HEIC vào một thư mục, rồi chạy một lệnh phù hợp. Đường dẫn có dấu cách cần đặt trong dấu nháy kép. Chỉ chọn một trong `--uml`, `--er`, `--graph`; `--photo` có thể dùng cùng chế độ đó.

Nếu chưa biết chế độ nào hợp với **lưu đồ chụp bằng điện thoại**, dùng lệnh so sánh:

```sh
python3 try_new_image.py "/duong/dan/anh_moi.jpg" --output results/thu_anh_moi
```

Lệnh này thử sáu cách cho ảnh chụp: UML chuẩn, viền hở, hai ngưỡng lọc bút xanh trên giấy ô ly, giấy kẻ ngang với viền kết hợp và ngưỡng thích nghi nối khe. Ảnh số nền trắng được thử thêm `digital_adaptive` không nắn trang. Mỗi lượt tạo thư mục mới và `index.html` có ảnh ký hiệu, mũi tên cùng số nút/cạnh từng cách. Bảng chỉ **ưu tiên xem trước** một chế độ nếu nó là kết quả duy nhất có đồ thị liên thông, đủ cạnh và hướng giả thuyết; khi nhiều chế độ ngang nhau, bảng không tự chọn. Đây không phải đánh giá đúng sai. Nếu ảnh bị xoay hoặc có phần thừa, thêm `--rotate 90|180|270 --crop X Y RỘNG CAO`; nếu chỉ muốn thử vài cách, thêm `--modes blue_ink blue_ink_strong open_strokes`. Với ảnh ER hoặc đồ thị đỉnh–cạnh, dùng `main.py --er` hoặc `main.py --graph` ở dưới. Muốn biết đúng sai thật sự vẫn cần gán nhãn ảnh mới rồi chạy `evaluate.py`.

```sh
python3 main.py "/duong/dan/anh_moi.jpg" --photo --output results/thu_anh_moi
python3 main.py "/duong/dan/so_do_hoat_dong.jpg" --photo --uml --output results/thu_uml
python3 main.py "/duong/dan/so_do_net_dut.jpg" --photo --uml --open-strokes --output results/thu_net_dut
python3 main.py "/duong/dan/so_do_er.jpg" --photo --er --output results/thu_er
python3 main.py "/duong/dan/do_thi.jpg" --photo --graph --output results/thu_do_thi
python3 batch.py "/duong/dan/thu_muc_anh" --photo --er --output results/thu_nhieu_anh
```

Sơ đồ khối thông thường dùng lệnh đầu; sơ đồ hoạt động UML dùng `--uml`; sơ đồ thực thể–liên kết dùng `--er`; đồ thị có các đỉnh oval dùng `--graph`. Có thể bỏ `--photo` khi ảnh đã được quét hoặc xuất trực tiếp từ máy tính. Lệnh `batch.py` cũng nhận `--uml` hoặc `--graph` thay cho `--er`. Ảnh trong cùng một lượt batch nên cùng loại sơ đồ vì mỗi lượt chỉ dùng một chế độ.

Khi ảnh điện thoại bị xoay hoặc lẫn bàn phím/mặt bàn, thêm `--rotate 90|180|270` (xoay theo chiều kim đồng hồ) và `--crop X Y RỘNG CAO`. Tọa độ vùng cắt tính trên ảnh **sau khi xoay**. Hai tùy chọn dùng cùng `--photo`; `raw_input.png` giữ ảnh gốc và `page_selection.png` cho thấy vùng đã xoay/cắt. Khi đánh giá nhãn đặt trên ảnh gốc, truyền cùng tùy chọn cho `evaluate.py` để đổi tọa độ nhãn. Xem ví dụ ảnh thật tại [IMG_3261](datasets/phone_real_er/README.md).

Sau khi chạy, mở `report.html` của ảnh hoặc `index.html` của batch. Xem `page_selection.png` để biết góc giấy đã chọn, `original.png` để xem ảnh sau xử lý, `detected.png` để xem các nút và `connections.png` để xem cạnh. `result.json` có số nút/cạnh và cảnh báo. Nếu `page_rectified` là `false`, cần chụp lại thấy rõ bốn góc giấy hoặc tự cắt vùng sơ đồ rồi chạy ảnh đã cắt; kết quả vẫn được tạo nhưng không được coi là đã nắn trang. Chỉ số nút/cạnh trong báo cáo là kết quả dự đoán, không phải độ chính xác.

Để **đo đúng sai** trên ảnh mới, dùng `prepare_photo_dataset.py` và `annotate.py` ở phần dưới để gán nhãn nút/cạnh trước, rồi dùng `evaluate.py` với cùng chế độ `--uml`, `--er` hoặc `--graph`. Nếu nhãn đặt trên ảnh chụp gốc, thêm `--photo`: trình đánh giá tự nắn trang và chuyển tọa độ nhãn sang ảnh đã nắn. Với đồ thị có cạnh song song hay vòng tự nối, cần thêm `edge_instances` thủ công vào `labels.json` như mẫu `datasets/web_graph_labeled/labels.json`; cửa sổ gán nhãn hiện chỉ ghi các cặp cạnh duy nhất. Bộ ảnh kiểm tra nên tách khỏi những ảnh dùng sửa thuật toán. Hiện chưa có đủ ảnh chụp điện thoại thật được gán nhãn để kết luận độ chính xác ngoài thực tế.

Ảnh viết tay có nét mảnh hoặc ánh sáng không đều có thể thử thêm `--adaptive` với `main.py`, `batch.py` và `evaluate.py`. Chế độ này dùng ngưỡng cục bộ thay cho Otsu; không tự bảo đảm kết quả tốt hơn. Bốn ảnh đã gán nhãn trong `datasets/user_flowcharts/verified_labels.json` cho thấy `images-5.jpeg` tăng từ 2/11 lên 9/11 nút ghép và `images-4.jpeg` tăng từ 5/6 lên 6/6; `images-2.png` vẫn không đọc được các viền nét đứt bằng bộ dò viền kín mặc định. So sánh hai báo cáo `results/user_flowcharts_verified_eval` và `results/user_flowcharts_adaptive_eval` trước khi chọn chế độ cho ảnh mới.

Với bản vẽ nét đứt tương phản cao, có thể thử `--uml --open-strokes`. Chế độ này đã khớp 10/10 ký hiệu và 11/11 cạnh trên `images-2.png`, cùng 5/5 ký hiệu và 4/4 cạnh trên [sơ đồ nét đứt tổng hợp](datasets/dashed_validation/flowchart.png), nhưng vẫn kém hơn các chế độ khác ở ba ảnh viết tay còn lại. Muốn kiểm tra phần dựng đồ thị riêng khi bộ dò viền thất bại, truyền `--uml --node-hints đường_dẫn_JSON` với khung ký hiệu vẽ tay. Mẫu cụ thể và cách chạy nằm trong [hướng dẫn bộ ảnh người dùng](datasets/user_flowcharts/README.md). Kết quả với `node_source: manual_hints` không được tính là nhận dạng tự động.

Ba [ảnh chụp mô phỏng](datasets/dashed_phone_validation/raw) của sơ đồ nét đứt, gồm góc chụp nghiêng, bóng và giấy kẻ ngang, đều khớp 5/5 ký hiệu và 4/4 cạnh sau `--photo --uml --open-strokes`; chạy lại bằng `python3 evaluate.py --labels datasets/dashed_phone_validation/raw/labels.json --photo --uml --open-strokes --output results/dashed_phone_raw_eval`. `--photo` chỉ cân bằng sáng khi đã tìm được trang giấy hoặc nền biến thiên mạnh; ảnh đã cắt sát với nền tương đối đều giữ mức sáng gốc. Đây là kiểm tra tổng hợp, chưa thay thế ảnh chụp thật mới.

Ảnh có viền hộp hở nhỏ có thể thử thêm `--close-gaps`; ví dụ `python3 main.py datasets/user_flowcharts/images-5.jpeg --uml --adaptive --close-gaps --output results/user_images5_closed`. Trên ảnh số 5, cách này ghép 11/11 nút, đúng loại 8/11 và đúng 11/11 cạnh vô hướng; báo cáo nhãn ở `results/user_images5_closed_eval/index.html`. Ảnh số 3 và 4 giảm độ đúng khi bật tùy chọn này, vì nét liền kề có thể dính vào nhau. Lệnh đánh giá `--only images-5.jpeg` chọn riêng ảnh số 5 trong bộ nhãn để tránh gộp chỉ số của ảnh cần cấu hình khác nhau.

Báo cáo đánh giá có `node_diagnostics.csv` và bảng **Ký hiệu chưa đúng**: `missed` là bỏ sót, `extra` là phát hiện thừa, `wrong_type` là tâm nút khớp nhưng loại hình sai. Dùng tọa độ tâm trong bảng để tìm đúng vị trí trên ảnh và kiểm tra lỗi.

`topology_exact_graphs` đếm ảnh có đủ nút và cạnh vô hướng đúng sau khi ghép tâm, dù còn sai loại hình. `exact_graphs` yêu cầu thêm loại hình của mọi nút đúng. Hai chỉ số được hiển thị riêng trong báo cáo để đánh giá đúng phần dựa trên đồ thị của đề tài.

Ảnh chụp trang giấy bằng điện thoại dùng `--photo`; nếu là sơ đồ hoạt động UML như PDF này, thêm `--uml`:

Trên macOS, lệnh đọc trực tiếp JPEG, PNG và WebP; HEIC/HEIF được chuyển tạm bằng `sips` của hệ thống trước khi xử lý, file gốc không bị thay đổi. Các lệnh xử lý một ảnh, xử lý thư mục và chuẩn bị bộ ảnh gán nhãn đều nhận các định dạng này.

Ảnh JPEG từ điện thoại được đọc theo trường EXIF Orientation để hình vào thuật toán đúng chiều hiển thị. PNG/TIFF tiếp tục giữ kênh alpha hoặc dữ liệu 16-bit khi đọc. Ảnh chụp xoay ngang hoặc ngược đầu vẫn có thể được xử lý nếu giấy và nét sơ đồ rõ; hãy xem ảnh sau xử lý trong báo cáo để xác nhận chiều và mép trang.

```sh
python3 main.py duong_dan_anh_chup.jpg --photo --uml --output results/anh_chup
python3 batch.py thu_muc_anh_chup --photo --uml --output results/anh_chup_hang_loat
```

Để gán nhãn và đánh giá ảnh chụp, tạo một thư mục mới gồm các ảnh đã nắn trang:

```sh
python3 prepare_photo_dataset.py thu_muc_anh_chup datasets/anh_chup_da_nan
python3 annotate.py datasets/anh_chup_da_nan
python3 evaluate.py --labels datasets/anh_chup_da_nan/labels.json --uml --output results/danh_gia_anh_chup
```

`photo_sources.json` ghi ảnh gốc và việc nắn trang; `labels.json` bắt đầu với `labeled: false`. Đánh giá dùng ảnh đã nắn nên tọa độ nhãn khớp với tọa độ thuật toán. Thư mục đích phải chưa tồn tại để tránh ghi đè nhãn đã làm.

`prepare_photo_dataset.py` chuẩn hóa toàn bộ ảnh trong thư mục tạm rồi mới đưa ra thư mục đích. Nếu một ảnh hỏng hoặc không đọc được, lệnh báo lỗi và xóa phần chuẩn bị tạm; bạn có thể sửa/xóa file lỗi và chạy lại mà không phải dọn một bộ nhãn dang dở.

Khi xử lý hàng loạt với `--photo`, `summary.csv` và `index.html` ghi trạng thái **Đã nắn / Chưa nắn** và **Có thể mờ** cho từng ảnh, cùng số ảnh có cảnh báo. `result.json` của mỗi ảnh lưu `photo_preprocessing.focus_score` và `possibly_blurred`; báo cáo ảnh cũng hiển thị cảnh báo. Điểm độ nét đo độ sắc của các nét sau khi nắn trang và cân bằng sáng; ngưỡng hiện tại chỉ được chọn trên ảnh mô phỏng, chưa hiệu chuẩn bằng ảnh điện thoại thật. Ảnh ít nét, ảnh có nhiều chữ hoặc nhiễu có thể cho cảnh báo sai hoặc bỏ sót. Hãy xem ảnh sau xử lý để xác nhận. Trạng thái xử lý `ok` chỉ cho biết chương trình chạy xong, không chứng minh nắn trang hay nhận dạng chính xác.

Chế độ `--photo` tìm bốn góc trang giấy bằng vùng sáng và đường viền, hỗ trợ nền tối hoặc nền sáng có mép giấy nhìn thấy được; sau đó nắn phối cảnh và cân bằng ánh sáng. `result.json` ghi `photo_preprocessing.page_rectified`; `original.png` trong kết quả là ảnh sau xử lý để kiểm tra tọa độ ký hiệu. Nếu không tìm được trang, chương trình giữ kích thước ảnh gốc, ghi `page_rectified: false` và vẫn cân bằng sáng. Ảnh chụp nên đủ rõ, thấy bốn góc và có độ tương phản ở mép giấy. Ảnh `datasets/activity_pdf/page_06_photo_simulated.png` là mô phỏng từ PDF, không phải ảnh chụp thật: chế độ này nhận 10 ký hiệu, 9 cạnh, 9 hướng trên ảnh đó. Cần kiểm tra thêm bằng ảnh điện thoại thực tế.

Với ảnh chụp trên giấy kẻ ngang, có thể thử `--photo --uml --remove-rules`. Tùy chọn này trừ độ đậm trung vị theo hướng dòng kẻ; `photo_preprocessing.ruled_lines_removed` cho biết ảnh có được xử lý hay không. Trên ảnh điện thoại thật `datasets/phone_real_flowchart/anhthat.jpg`, kết hợp thêm `--hybrid-strokes` khớp nhãn 14/14 ký hiệu và 14/14 cạnh; đây là ảnh đã dùng để phát triển thuật toán nên chưa chứng minh độ chính xác trên ảnh mới. Một ảnh mô phỏng có dòng kẻ bị mất một cạnh khi dùng bước giảm dòng, nên tùy chọn mặc định tắt. Chi tiết và lệnh chạy ở `datasets/phone_real_flowchart/README.md`.

Nếu nét bút xanh/tím nằm trên giấy ô ly nhạt, thử `--photo --uml --blue-ink --open-strokes`. Bộ lọc màu giữ mực có độ bão hòa lớn hơn lưới in; không dùng chung với `--remove-rules`. [Ảnh viết tay mới](datasets/new_handdrawn_flowchart/README.md) hiện có 10/10 tâm và loại ký hiệu, 13/13 cạnh khớp bản nhãn nháp, gồm một oval được đề xuất từ nét mực mờ. Thêm `--infer-topology` để xuất ảnh và ma trận hướng đi giả thuyết: 4 cạnh đọc đầu mũi tên, 9 cạnh suy từ cấu trúc. Các cạnh vòng và hướng vẫn chưa có nhãn xác nhận.

[Hai ảnh mới của người dùng](datasets/new_pair_validation/README.md) cho thấy hai trường hợp cần đọc riêng: ảnh viết tay có hai dây giữa cùng một cặp nút theo hai chiều, còn ảnh vẽ trên máy có dòng kết thúc không nằm trong ký hiệu. Với ảnh viết tay này, dùng thêm `--blue-ink-saturation 20` để giảm ký hiệu giả từ lưới. `return_wires` trong `result.json` và `flow_hypothesis.graphml` giữ dây quay lại; `edge_count` của đồ thị vô hướng vẫn là số cặp nút duy nhất. `evaluate.py` nhận trường nhãn tùy chọn `flow_edges` để chấm riêng các cung, kể cả hai chiều giữa cùng một cặp nút. Trên ảnh phát triển này, giả thuyết khớp 5/5 cung đã gán nhãn; kết quả không phản ánh độ chính xác trên ảnh mới độc lập. Cửa sổ `annotate.py` chưa hỗ trợ nhập `flow_edges`, nên cần sửa JSON thủ công khi chấm dây vòng kiểu này.

Có thể thêm `--hybrid-strokes` cùng `--uml` để thử bổ sung các khung chữ nhật có viền hở. Bản kết hợp đầu tiên cho 9/14 ký hiệu đúng vị trí và loại, 9/14 cạnh đúng trên ảnh thật. Chế độ này có thể tạo khung giả trên ảnh khác; các kết quả này đo trên chính ảnh dùng phát triển chức năng.

Sau khi bổ sung dò cặp cạnh đứng và kiểm tra nét bút trong khoảng nối, cùng lệnh trên hiện khớp 14/14 tâm và loại ký hiệu, 14/14 cạnh vô hướng của ảnh thật đã gán nhãn. Bước sửa cạnh chỉ dùng với ảnh giấy kẻ có `--remove-rules`. Đây là kết quả trên **một ảnh đã dùng để chỉnh thuật toán**, không phải phép đo độ chính xác trên ảnh mới; hộp bao, chữ và hướng mũi tên chưa được chấm.

Hai ảnh viết tay khác từ người dùng nằm ở `datasets/handdrawn_validation`. Ảnh “Lamp doesn't work” là kiểm tra riêng: `--uml --hybrid-strokes` đúng 6/6 ký hiệu và 5/5 cạnh. Ảnh vòng lặp ban đầu chỉ đúng 2/11 tâm ở chế độ UML thường; `--uml --adaptive --close-gaps` đạt 11/11 tâm và cạnh, 8/11 loại trong lần thử đầu. Sau khi dùng ảnh đó sửa phân loại hình dẹt, điểm loại hiện là 10/11; ảnh vòng lặp từ đây là dữ liệu phát triển. Xem [ghi chú kiểm tra ảnh viết tay](datasets/handdrawn_validation/README.md) để chạy lại và hiểu giới hạn.

Thử `--uml --auto-preprocess` để chương trình kiểm tra xem đồ thị Otsu có quá rời rạc hay không; khi cần, nó thử thêm ngưỡng thích nghi và nối khe hở, rồi chỉ chọn nếu đồ thị thử có thêm nút và cấu trúc hợp lý. Có thể dùng cùng `--hybrid-strokes`; `--auto-preprocess` không dùng chung với `--adaptive`, `--close-gaps` hoặc `--open-strokes`. `result.json` ghi chế độ thực tế trong `auto_preprocessing` và `preprocessing_mode`. Trên hai ảnh viết tay đã gán nhãn, ảnh đèn giữ Otsu, ảnh vòng lặp chọn ngưỡng thích nghi và nối khe hở; các ảnh này cũng đã dùng để chọn tiêu chí nên cần thêm ảnh độc lập trước khi suy rộng.

Nhãn chiều mũi tên đã được thêm cho hai ảnh này. Sau khi bổ sung kiểm tra độ loe đầu mũi tên vào hộp chữ nhật trên ảnh nhỏ, bộ dò trực tiếp đúng 4/5 hướng ảnh đèn và 9/11 hướng ảnh vòng lặp, không còn hướng đảo ở hai ảnh này. Kết quả suy luận từ cấu trúc được ghi riêng, không thay thế hướng quan sát trực tiếp. Đồ thị vô hướng khớp nhãn vẫn cần kiểm tra chiều khi dùng để đọc luồng xử lý.

Sau khi nắn, ảnh có cạnh dài hơn 2600 pixel được thu nhỏ để giới hạn bộ nhớ và thời gian xử lý. `photo_preprocessing.page_size_before_resize`, `resize_scale` và `size` trong `result.json` ghi kích thước trước/sau cùng tỷ lệ thực tế trên hai trục; mọi tọa độ nút trong kết quả là tọa độ của ảnh đã chuẩn hóa. Bộ tạo dữ liệu gán nhãn cũng lưu các trường này trong `photo_sources.json`, nên nhãn vẫn khớp ảnh đã chuẩn hóa.

`generate_photo_stress.py` tạo bốn biến thể ảnh chụp giả từ trang 6: nền tối, nền sáng, bóng đổ và mờ/nhiễu. Nhãn hình học được biến đổi theo phối cảnh từ nhãn trang 6; kết quả ở `results/photo_stress/index.html`. Sau khi dùng chính bộ này để sửa thuật toán, cả 4/4 đồ thị khớp nhãn và 36/36 hướng được nhận đúng, 0 hướng sai. Các ảnh này là dữ liệu phát triển tổng hợp, không phải phép đo trên ảnh điện thoại thật. Chế độ UML dùng ảnh xám để tìm vòng kết thúc có viền nhạt và bán kính tìm dây nhỏ hơn để tránh nối thừa.

Có thể thử cùng biến đổi với trang đã gán nhãn khác: `python3 generate_photo_stress.py --labels datasets/activity_pdf/page08_holdout_labels.json --output datasets/photo_stress_page08`. Báo cáo hiện có tại `results/photo_stress_page08/index.html`: 4/4 đồ thị và 36/36 hướng đúng trên các biến thể trang 8. Trang 8 trước đây chỉ được giữ riêng khi đánh giá PDF gốc; các biến thể ảnh chụp này là bài thử tổng hợp bổ sung, không thay thế ảnh điện thoại thật.

Báo cáo của `--photo` có thêm `raw_input.png` (ảnh chụp ban đầu) và `page_selection.png` (bốn góc giấy được chọn). `result.json` lưu `photo_preprocessing.page_corners` theo thứ tự trên trái, trên phải, dưới phải, dưới trái, và `boundary_method` (`brightness` hoặc `edges`). Khi không tìm được trang, `page_corners` và `boundary_method` là `null`; ảnh đánh dấu ghi rõ không tìm được viền trang. Kiểm tra hai ảnh này trước khi dựa vào kết quả nhận dạng.

```sh
python3 main.py sodo.png --output results/linear
python3 main.py sample_branch.png --output results/branch
python3 main.py sample_decision.png --output results/decision
python3 main.py sodo.png
python3 batch.py .
python3 evaluate.py
python3 benchmark.py
python3 -m unittest discover -v
```

Để kiểm tra ảnh mới độc lập: đặt ảnh vào một thư mục riêng, chạy `python3 annotate.py DUONG_DAN_THU_MUC`. Trong cửa sổ gán nhãn, chọn loại hình và bấm vào tâm mỗi ký hiệu; bấm lại ký hiệu để đổi loại, bấm chuột phải để xóa nút cùng các cạnh của nó. Chuyển sang **Nối cạnh** để chọn từng cặp nút. Chọn **Chiều mũi tên** rồi bấm nút nguồn, nút đích cho từng cạnh có mũi tên; cạnh chưa rõ hướng chỉ cần giữ ở chế độ Nối cạnh. Bấm **Không có mũi tên** nếu ảnh đã được kiểm tra và hoàn toàn không có mũi tên, rồi bấm **Xác nhận nhãn** cho mỗi ảnh. Nhãn lưu tại `labels.json` cùng thư mục; có thể đóng và mở lại để làm tiếp. Lệnh `python3 prepare_dataset.py DUONG_DAN_THU_MUC` cũng tạo mẫu nhãn để sửa thủ công trong JSON. Sau đó chạy `python3 evaluate.py --labels DUONG_DAN_THU_MUC/labels.json --output results/real_evaluation`. Công cụ sẽ từ chối đánh giá nếu còn ảnh chưa xác nhận. Không dùng chính các ảnh mẫu trong dự án để kết luận độ chính xác ngoài thực tế.

Để đánh giá **chiều mũi tên**, gán tất cả các cạnh có mũi tên bằng chế độ Chiều mũi tên. Chọn lại cùng chiều để xóa nhãn hướng, chọn chiều ngược để đảo hướng; xóa cạnh hoặc nút cũng xóa nhãn hướng liên quan. File `labels.json` lưu `directed_edges` theo cặp `[nguồn, đích]`. Ảnh không có trường này sẽ không được tính chỉ số hướng; ảnh đã kiểm tra và không có mũi tên dùng danh sách rỗng.

Lệnh xử lý một ảnh không có `--output` tự tạo thư mục riêng trong `results/`, kể cả khi chạy lại cùng ảnh. Khi đặt `--output` cụ thể, các file cùng tên trong thư mục đó sẽ được cập nhật. Batch và giao diện tự tạo thư mục mới. Công cụ đánh giá dùng thư mục đầu ra cố định nếu bạn không đổi `--output`.

## 3. Các module

Chế độ UML thử nghiệm cho trang PDF:

```sh
python3 main.py datasets/activity_pdf/page_06.png --uml --output results/activity_page06_uml
python3 evaluate.py --labels datasets/activity_pdf/labels.json --uml --output results/activity_pdf_evaluation
```

Nhận dạng đồ thị trước hết thử so khớp toàn bộ cấu trúc cùng loại hình ký hiệu với các mẫu; nếu chưa khớp, phân loại cấu trúc liên thông tổng quát như đường đi, chu trình, hình sao hoặc cây mà không ràng buộc loại nút. Kết quả tổng quát được đánh dấu `topology_only` trong `template_recognition`, không khẳng định ngữ nghĩa hay hướng đọc sơ đồ.

Ảnh kiểm tra tải từ Wikimedia Commons nằm trong `datasets/web_diagrams`; `SOURCES.md` lưu tác giả, giấy phép và liên kết nguồn. Với ảnh có nút tô xanh và dây đỏ, chế độ UML tách màu nút/dây trước khi dựng đồ thị. Trên `flowchart_example.png`, cách tách màu hiện nhận 11 nút, 9 cạnh, 2 hướng mũi tên; đồ thị vẫn rời rạc và thiếu ký hiệu ở vùng bị cắt khỏi ảnh. Báo cáo ở `results/web_flowchart_palette_v1`. `datasets/web_diagrams/labels.json` chứa năm ảnh chưa xác nhận; ba ảnh đầu có nhãn nháp tự động, hai ảnh mới có nhãn trống. Bộ dò của `main.py` và `evaluate.py` dùng chung một đường xử lý để số đo khớp chế độ nhận dạng. Trang PDF đã gán nhãn số 6 vẫn đạt 10/10 nút, 9/9 cạnh và 9/9 hướng sau khi giới hạn xử lý màu cho ảnh phù hợp. Chế độ `--graph` cho ảnh `graph_example.png` được đánh giá riêng bên dưới.

Mẫu web `BasicFlowDiagram.png` được sao chép vào `datasets/web_basic_flow_labeled` và gán nhãn thủ công bốn ký hiệu (bắt đầu, xử lý, quyết định, kết thúc) cùng ba cặp cạnh vô hướng. Báo cáo `results/web_basic_flow_evaluation` hiện đạt 4/4 nút đúng vị trí và loại, 3/3 cạnh đúng. Đường từ quyết định quay lại xử lý và đường từ xử lý đến quyết định cùng nối một cặp nút nên phép đánh giá vô hướng gộp chúng thành một cạnh; chưa đo được vòng lặp có hướng hoặc nhãn YES/NO. Đây là một ảnh web đã dùng để sửa thuật toán, không phải độ chính xác trên tập kiểm tra độc lập.

Đồ thị đỉnh–cạnh có các đỉnh oval kích thước tương tự nhau dùng `python3 main.py ANH.png --graph`. Trên ảnh Wikimedia `graph_example.png`, chế độ này loại hai vùng giả do khoảng giữa cạnh song song và vòng tự nối; báo cáo `results/graph_core_check` khớp 4/4 đỉnh, 3/3 cặp cạnh và 5/5 cạnh riêng lẻ với nhãn ở `datasets/web_graph_labeled/labels.json`. `edge_instances` trong JSON và `multigraph.graphml` giữ từng nét nối riêng: ảnh này có hai cạnh song song và một vòng tự nối. Chạy lại: `python3 evaluate.py --labels datasets/web_graph_labeled/labels.json --graph --output results/graph_core_check`. Kiểm tra thêm trên bản thu nhỏ 70%, ảnh có bóng và bản xoay 90° vẫn tìm đủ 5 cạnh riêng lẻ; ảnh có bóng dùng `--adaptive`. Các biến thể này tạo từ chính ảnh dùng phát triển chức năng, chưa đánh giá trên ảnh đồ thị bội độc lập.

Hai ảnh mới tìm trên Wikimedia Commons ở `datasets/external_test`, nguồn và giấy phép ghi trong `SOURCES.md` cùng thư mục. `er_simple_cc0.png` là sơ đồ ER sạch với 2 thực thể, 1 quan hệ, 5 thuộc tính và 7 đường nối. Lần chạy đầu bằng `--er` khớp 8/8 ký hiệu và 7/7 cạnh với `er_simple_labels.json`; báo cáo ở `results/external_er_evaluation/index.html`. `flowchart_consensus_public_domain.png` là lưu đồ phân nhánh có nhãn thủ công `flowchart_consensus_labels.json` gồm 17 ký hiệu và 17 cạnh. Lần đo đầu với `--uml` nhận đúng vị trí 11/17 ký hiệu, đúng loại 5/11 và đúng 11/17 cạnh. Sau khi dùng ảnh này để sửa bộ dò chấm đầu vào dính dây, hộp bo góc nhỏ và hộp bị cắt ở mép dưới, báo cáo `results/external_flowchart_consensus_uml_eval/index.html` đạt 17/17 ký hiệu đúng loại và 17/17 cạnh. Đây là kết quả trên ảnh dùng sửa thuật toán, không phải độ chính xác độc lập. Kiểm tra lại hai trang PDF gán nhãn và tám ảnh chụp giả: tất cả vẫn khớp đồ thị; ảnh chụp giả vẫn khớp đủ 72 hướng. Cả hai ảnh web đều là sơ đồ kỹ thuật số, không thay thế ảnh chụp điện thoại thật.

Ảnh `factorial_flowchart.png` được giữ riêng và gán nhãn thủ công tại `datasets/web_factorial_holdout/labels.json` trước khi chỉnh thuật toán theo ảnh. Mẫu có tám ký hiệu và tám cạnh vô hướng, gồm nhánh và vòng lặp. Bản nhãn đầu dùng `unknown` cho hai hình bình hành vì từ vựng khi đó chưa hỗ trợ; bản hiện tại đã gán `parallelogram` và bộ dò có nhận loại này. Báo cáo ban đầu `results/web_factorial_holdout` cho thấy node precision/recall đều 0,625 và edge precision/recall đều 0,25; loại nút đúng trên các nút khớp là 0. Đây là một mẫu web độc lập nhỏ tại thời điểm đầu, không suy rộng thành độ chính xác chung.

Sau khi dùng chính ảnh giai thừa để điều chỉnh phân loại contour có bóng đổ, báo cáo `results/web_factorial_after_shape_fix` cho thấy độ đúng loại của các nút khớp tăng từ 0 lên 1,0; node precision/recall và edge precision/recall vẫn lần lượt là 0,625 và 0,25. Từ bước này, ảnh giai thừa là dữ liệu phát triển, không còn là mẫu độc lập cho phiên bản hiện tại. Trang UML số 6 vẫn giữ 10/10 nút, 9/9 cạnh và hướng.

Với sơ đồ UML rất nhỏ (cạnh ngắn hơn 240 pixel), chương trình tự thử suy luận hướng từ cấu trúc. Với ảnh lớn hơn, dùng `--uml --infer-topology` khi muốn thử suy luận này; trên ảnh thiếu nút/cạnh, suy luận có thể sai. `result.json` ghi `inferred_from`, `inferred_to` và `direction_basis: graph_topology`. `direction` vẫn giữ riêng kết quả dò đầu mũi tên trực tiếp; không tính hướng suy luận là hướng nhìn thấy trong ảnh. Khi dùng `--infer-topology`, `directed_connections.png` vẽ hướng quan sát màu xanh lá, hướng suy luận màu cam; `flow_edges.csv`, `flow_adjacency.csv` và `flow_hypothesis.graphml` lưu giả thuyết chung. `flow_hypothesis.complete` chỉ báo mọi cạnh đã có chiều giả thuyết, không phải độ chính xác. Nếu hai cách mâu thuẫn, ảnh đánh dấu đỏ và `direction_conflicts` hiển thị cả hai chiều, không tự chọn một chiều làm kết quả chắc chắn.

Kiểm tra hồi quy hướng trên ảnh giai thừa tại `results/direction_factorial_eval`: bộ dò từng gán cùng đầu mũi tên của nhánh vào khối bên trái cho cả dây vòng khác. Quy tắc ưu tiên dây thẳng hàng với cổng nối đã bỏ hướng giả đó; kết quả hiện có 1 hướng nhìn thấy đúng, 0 hướng ngược. `evaluate.py --infer-topology` chấm thêm hướng đi kết hợp từ đầu mũi tên và cấu trúc; ảnh giai thừa đạt 8/8, ảnh đèn `results/direction_lamp_eval` đạt 5/5 và ảnh vòng lặp `results/direction_loop_eval` đạt 11/11 hướng có nhãn. Riêng hướng đọc trực tiếp của hai ảnh viết tay vẫn là 4/5 và 9/11. Các ảnh này đã được dùng để sửa thuật toán, nên số liệu chỉ là kiểm tra hồi quy; nhãn nháp của ảnh ô ly không được tính là nhãn chuẩn.

Để đo trên bộ ảnh khác đã gán `directed_edges` hoặc `flow_edges`, chạy `python3 evaluate.py --labels DUONG_DAN/labels.json --uml --infer-topology --output results/direction_eval`. `directed_edges` chấm đầu mũi tên nhìn thấy; `flow_edges` chấm từng cung của hướng đi, cho phép hai chiều giữa cùng một cặp nút. Báo cáo ghi precision/recall cho đầu mũi tên, hướng suy từ cấu trúc và hướng đi kết hợp. `flow_direction_diagnostics.csv` liệt kê cung đúng, ngược, thiếu, thừa hoặc có nút không ghép được. Ảnh không có nhãn tương ứng sẽ không được tính vào chỉ số đó.

Sơ đồ thực thể–liên kết có thể chạy bằng `python3 main.py anh.jpg --er --output results/er`. Đây là một dạng sơ đồ để thử pipeline chung, không phải phạm vi duy nhất của đề tài. Chế độ này xuất đồ thị vô hướng; hình chữ nhật, hình thoi và oval lần lượt là ứng viên thực thể, quan hệ và thuộc tính. `--er-basic-structure` thử lọc cạnh oval–oval và oval–hình thoi; chỉ dùng khi không có thuộc tính phức hợp hoặc thuộc tính gắn vào quan hệ. Danh sách cạnh bị loại được ghi trong `result.json`, và `evaluate.py` nhận cùng cờ này. Hiện chưa đọc tên tự động hoặc lực lượng kết hợp. Ảnh `datasets/phone_real/IMG_3259_page.jpg` đã nắn thủ công; kết quả còn nút/cạnh thiếu hoặc sai. `datasets/phone_real_er/labels.json` là nhãn nháp, chưa xác nhận. Có thể sửa trong `python3 annotate.py datasets/phone_real_er` và đánh giá bằng `python3 evaluate.py --labels datasets/phone_real_er/labels.json --er --output results/phone_real_er_evaluation`.

Lệnh đánh giá chỉ chạy khi đã hoàn thành nhãn. `--uml` nhận thêm `start` (chấm đặc), `end` (vòng tròn kết thúc), giảm ngưỡng diện tích để bắt hình thoi nhỏ và loại các vùng khung/chú thích quá lớn. Bộ lọc dùng tỷ lệ kích thước trên toàn trang và bỏ vùng tiêu đề trên cùng khi dò điểm bắt đầu/kết thúc; ảnh cắt sát hoặc bố cục khác có thể cần điều chỉnh. Trên trang 6, đã nhận được 6 rectangle, 1 diamond, 1 start, 2 end, loại được khối chú thích. Sau khi gỡ đường khung chia làn dài và giảm vùng che quanh ký hiệu xuống 0,3% cạnh ngắn, đồ thị có 9/9 cạnh vô hướng khớp nhãn được đối chiếu bằng mắt. Chế độ UML dùng ngưỡng cho đầu mũi tên nhỏ và thử cả trục vuông góc khi đoạn nối gấp khúc: 9/9 hướng đúng, không có hướng đảo ngược sau khi giới hạn vùng dò sát trục dây ở hình thoi. Nhãn trang 6 ở `datasets/activity_pdf/page06_labels.json`, báo cáo ở `results/activity_page06_evaluation/index.html`. Đây là ảnh đã dùng sửa thuật toán nên không phải đánh giá độc lập. Chế độ mặc định giữ nguyên cho bộ sơ đồ đơn giản.

Nhập PDF trên macOS bằng PDFKit (cần lệnh `swift`):

```sh
swift import_pdf.swift DUONG_DAN.pdf datasets/pdf_moi 2200
python3 prepare_dataset.py datasets/pdf_moi
python3 batch.py datasets/pdf_moi --output results/pdf_moi
```

Mỗi trang được xuất thành PNG, cạnh dài khoảng 2200 pixel. Thư mục đích phải chưa tồn tại. `source.json` lưu nguồn và số trang; `labels.json` khởi tạo với `labeled: false`, cần gán nhãn trước khi đánh giá độ chính xác. Không dùng chữ trích xuất từ PDF làm kết quả nhận dạng ảnh.

Tài liệu 12 chức năng đã được nhập vào `datasets/activity_pdf`. Lượt chạy đầu nằm trong `results/activity_pdf_baseline/4c46c24581f04d1d9a7ece559987fb76/index.html`. Trạng thái `ok` chỉ có nghĩa xử lý hoàn tất. Quan sát trang 6 cho thấy nhận được sáu khối xử lý, nhận nhầm vùng chú thích cuối trang, bỏ sót hình thoi nhỏ và các ký hiệu UML bắt đầu/kết thúc. Chưa có nhãn đầy đủ nên chưa tính độ chính xác trên tài liệu này. Các trang đã xem và dùng chỉnh thuật toán không được coi là tập kiểm tra độc lập nữa.

Chế độ UML hiện gỡ đường chia làn trước khi tìm ký hiệu, tránh nhận nhầm các vùng kín do đường chia làn cắt qua dây. Sau khi gỡ khung, chương trình nối lại khe ngang rất nhỏ trên đường dây. Trang 7 (tìm kiếm và lọc sản phẩm) hiện có 10 ký hiệu, 9 cạnh vô hướng theo đối chiếu trực quan; báo cáo ở `results/activity_page07_uml/report.html`. Trang 7 cũng đã dùng để sửa thuật toán, nên cần giữ các trang khác cho lượt kiểm tra cuối.

Trang 8 (cập nhật thông tin cá nhân) được gán nhãn sau khi cố định bản sửa UML của trang 7, không dùng để chỉnh thuật toán trong lượt đánh giá này. Nhãn ở `datasets/activity_pdf/page08_holdout_labels.json` dùng ID 100–109 độc lập với ID phát hiện. Báo cáo `results/activity_page08_holdout/index.html` ghi 10/10 ký hiệu, 9/9 cạnh vô hướng, 9/9 hướng mũi tên đúng sau bản sửa vùng dò hình thoi. Trang 8 ban đầu đạt 8/9 hướng trước bản sửa này; từ đây trang 8 đã tham gia kiểm tra hồi quy và không còn là phép đo chưa dùng để chỉnh thuật toán. Đây là một trang PDF kỹ thuật số, chưa phải ảnh chụp điện thoại và số mẫu quá ít để suy rộng độ chính xác.

Tạo và đánh giá bộ sơ đồ tuyến tính tổng hợp mới (thư mục đích phải chưa tồn tại):

```sh
python3 generate_validation_dataset.py --output datasets/new_validation --seed 2026
python3 evaluate.py --labels datasets/new_validation/labels.json --output results/new_validation
```

Lệnh tạo 24 ảnh và nhãn từ tọa độ vẽ: ba kích thước, hai bố cục ngang/dọc, mũi tên thuận/ngược/hỗn hợp hoặc không có mũi tên. `seed` giúp tái lập vị trí và kích thước hình. Bộ đã chạy nằm ở `datasets/generated_validation`, báo cáo ở `results/generated_validation/index.html`: 24/24 đồ thị và 36/36 hướng đúng, không gán hướng sai cho sáu ảnh không có mũi tên. Bộ này chỉ gồm sơ đồ tuyến tính tổng hợp, chưa đại diện cho ảnh chụp, chữ viết tay hoặc sơ đồ phân nhánh phức tạp.

| File | Vai trò |
|---|---|
| `main.py` | Tiền xử lý, điều phối, xuất JSON và ảnh |
| `image_io.py` | Đọc đường dẫn Unicode, ghép alpha trên nền trắng, chuẩn hóa ảnh xám/16-bit, báo lỗi lưu ảnh |
| `recognition.py` | Phát hiện vùng bên trong ký hiệu, phân loại hình và tìm đường nối |
| `graph_analysis.py` | Phân tích cấu trúc, vẽ đồ thị |
| `graph_templates.py` | So khớp toàn bộ đồ thị với mẫu bằng đẳng cấu có nhãn loại ký hiệu |
| `gui.py` | Giao diện desktop |
| `batch.py` | Xử lý thư mục, tổng hợp CSV |
| `sample_labels.json` | Nhãn tâm, loại ký hiệu và cạnh của bốn ảnh mẫu |
| `prepare_dataset.py` | Lập mẫu nhãn cho ảnh kiểm tra mới, giữ nguyên nhãn đã nhập |
| `annotate.py` | Gán nhãn nút và cạnh bằng chuột trên ảnh kiểm tra mới |
| `evaluate.py` | Ghép nút theo tọa độ và tính chỉ số đánh giá |
| `benchmark.py` | Tạo biến thể thu nhỏ, mờ, nhiễu, xoay và đánh giá |
| `test_*.py` | Kiểm thử thuật toán, đánh giá và batch |

## 4. Nguyên lý để trình bày

1. Chuyển ảnh sang xám, làm mờ Gaussian, đo nền ở mép ảnh rồi nhị phân hóa Otsu theo chiều phù hợp với nền sáng hoặc nền tối.
2. Tìm contour theo cây phân cấp. Các vùng bên trong viền kín cho vị trí ký hiệu; đường nối bên ngoài không làm phình hộp ký hiệu như contour ngoài cùng.
3. Xấp xỉ đa giác, đo góc cạnh và tỷ lệ diện tích để phân loại rectangle, diamond, oval; vùng chưa phù hợp được gán unknown.
4. Che vùng ký hiệu; tìm các thành phần nét mực còn lại và liên hệ với các nút ở gần. Dây có nhiều nhánh được tách theo vị trí tương đối của các ký hiệu ở trục ngang hoặc dọc.
5. Tạo đồ thị NetworkX vô hướng, đếm nút/cạnh, kiểm tra liên thông, chu trình vô hướng và phân nhánh theo bố cục.

`summary.warnings` trong JSON và dòng trạng thái giao diện nhắc kiểm tra khi ảnh trống, có nút rời, ký hiệu chưa rõ loại hoặc có chu trình vô hướng. Cảnh báo chỉ dựa trên cấu trúc suy ra, không phải điểm tin cậy thống kê.

Sơ đồ có nút hình thoi tách thành ít nhất hai nhánh được gán loại `decision_layout`; dạng phân nhánh khác là `branching_layout`. `layout_axis` cho biết trục phân bố nút ngang hoặc dọc. Đây là phân loại theo hình và vị trí, chưa đọc chữ trên cạnh.

Không có bước huấn luyện mô hình học máy trong phiên bản này.

`summary.template_recognition` trong `result.json` bổ sung nhận dạng bằng đẳng cấu đồ thị NetworkX: so sánh chính xác các nút, loại hình và cạnh vô hướng, không dùng tọa độ hay thứ tự ID. Thư viện hiện có bốn mẫu: `linear_process` (oval–rectangle–oval), `decision_two_branches` (một hình thoi nối ba oval), `two_process_branches` (hai nhánh xử lý), `two_isolated_terminals` (hai oval rời nhau). `matches` chứa tên mẫu và `node_mapping`, là một cách ghép nút hợp lệ; các nút đối xứng có thể đổi chỗ. `no_match` nghĩa là không khớp thư viện hiện tại, không có nghĩa sơ đồ sai. Kết quả này không suy ra hướng hoặc ý nghĩa nội dung; hướng vẫn do bộ dò mũi tên xác định. Có thể mở rộng danh sách `TEMPLATES` trong `graph_templates.py`.

`summary.flow_structure` kiểm tra một số luật sơ đồ khối đơn giản khi tất cả cạnh đã rõ hướng: đúng một oval bắt đầu, có oval kết thúc, mỗi rectangle một đường ra, mỗi diamond hai nhánh ra và các nút đi tới được từ điểm bắt đầu. `status: not_checked` nghĩa là chưa đủ hướng; `issues` liệt kê những chỗ cần xem lại. Đây là kiểm tra theo quy ước của đề tài, không phải xác nhận sơ đồ đúng mọi chuẩn hay đã đọc nội dung chữ.

## 5. Kết quả xuất ra

Mỗi ảnh có `report.html`, `original.png`, `result.json`, `adjacency.csv`, `binary.png`, `detected.png`, `connections.png`, `graph.png`, `graph.graphml`, `detected_directions.graphml`. Mở `report.html` bằng trình duyệt để xem toàn bộ kết quả; giữ các file cùng thư mục để ảnh và liên kết hoạt động. JSON có danh sách kề `adjacency`; CSV là ma trận kề với thứ tự hàng/cột theo ID nút. Ảnh `connections.png` phủ đoạn xanh nối tâm các nút có cạnh; đây là hình minh họa cạnh được suy ra, không phải nét mực được dò theo từng pixel. ID nút được xếp theo tọa độ; đồ thị nền vẫn vô hướng (`directed: false`). Một cạnh có `direction: "arrowhead"` dùng `from → to` theo đầu mũi tên được phát hiện; `direction: "unknown"` chỉ có hai đầu nối. `known_direction_adjacency` và `detected_directions.graphml` chỉ chứa các cung đã nhận được hướng; chúng không tự gán chiều cho cạnh chưa rõ. `flow_start_nodes`, `flow_end_nodes` và `directed_cycle_count` chỉ kết luận đầy đủ khi `direction_complete` là `true`. Bộ dò đầu mũi tên hỗ trợ đường nối ngang/dọc đơn giản bằng cách xoay ảnh để tái dùng phép dò trục dọc, chưa đánh giá hướng mũi tên trên tập ảnh độc lập. Hộp ký hiệu mô tả viền phía trong nên hơi nhỏ hơn hình gốc.

`processing_ms` đo thời gian xử lý ảnh từ tiền xử lý đến dựng đồ thị; không tính thời gian đọc ảnh, vẽ và lưu file. Máy khác nhau sẽ có thời gian khác nhau.
Trong kết quả xử lý hàng loạt, `total_ms` tính thêm thời gian đọc ảnh, tạo ảnh kết quả và ghi báo cáo. Ảnh lỗi không có giá trị `processing_ms`.

Đánh giá ghép nút một-một theo tâm, ngưỡng 2% cạnh ngắn của ảnh; không phụ thuộc thứ tự ID. Precision/recall nút đo khả năng định vị. Độ chính xác loại hình tính trên các nút đã ghép. Cạnh được so sánh sau khi ánh xạ ID. `exact` yêu cầu đúng toàn bộ nút, loại hình và cạnh vô hướng. Nếu có `directed_edges: [[id_nguon, id_dich], ...]` trong nhãn, công cụ tính riêng precision/recall hướng cạnh; danh sách này phải chứa mọi cạnh đã xác nhận hướng, kể cả danh sách rỗng nếu ảnh không có mũi tên. Ảnh không có trường này sẽ không được tính vào chỉ số hướng. `direction_exact_images` chỉ xét phần hướng của các ảnh có nhãn hướng. `benchmark.py` tính cả đồ thị vô hướng và hướng cạnh riêng trên ảnh biến đổi khi có nhãn hướng. Báo cáo thực nghiệm có `direction_diagnostics.csv`, ghi từng cạnh gán nhãn là `correct`, `unknown` (chưa rõ hướng), `reversed` (ngược chiều), `missing_graph_edge` (thiếu cạnh) hoặc `unmatched_node` (thiếu nút); trang `index.html` liệt kê các cạnh chưa đúng.
Sau `evaluate.py`, mở `index.html` trong thư mục kết quả để xem chỉ số tổng hợp, ma trận nhầm lẫn loại ký hiệu, các cạnh chưa nhận đúng hướng và từng ảnh; các trường hợp mẫu số bằng 0 được ghi là không xác định. `shape_confusion.csv` lưu cùng ma trận: hàng là nhãn đúng, cột là loại dự đoán; cột `missed` đếm nút bỏ sót và hàng `extra` đếm nút phát hiện thừa. `direction_diagnostics.csv` ghi trạng thái của từng cạnh có nhãn hướng. Các báo cáo dùng cùng phép ghép nút theo tâm với ngưỡng 2% cạnh ngắn.

## 6. Phạm vi và hạn chế

Bộ phân nhánh bổ sung được tạo bằng `python3 generate_branch_validation.py --output datasets/branch_validation` (thư mục đích phải chưa tồn tại), đánh giá bằng `python3 evaluate.py --labels datasets/branch_validation/labels.json --output results/branch_validation`. Có 12 ảnh với hình thoi, đường nối gấp khúc, ba kích thước và bố cục ngang/dọc. Các ảnh đảo hướng dùng để kiểm tra mũi tên, không khẳng định đúng quy tắc sơ đồ khối. Bộ dò đã bổ sung tìm đầu mũi tên ở cạnh bên hình thoi khi trục nối tâm không trùng hướng đoạn dây cuối. Kết quả từ 24/36 lên 36/36 hướng đúng, 12/12 đồ thị đúng; đây là bộ tổng hợp đã dùng để sửa thuật toán, không còn là tập kiểm tra độc lập.

Sau khi giới hạn vùng dò đầu mũi tên theo 45% khoảng trống giữa hai hộp ký hiệu, bộ thực nghiệm hiện đạt 28/28 đồ thị vô hướng và 63/63 hướng đúng (9 hướng × 7 biến thể), gồm cả thu nhỏ. Quy tắc này tránh vùng dò ở đầu nguồn chạm vào cánh mũi tên gần đích khi đoạn nối ngắn. Các số liệu chỉ áp dụng cho bộ mẫu phát triển đã sửa bên dưới; chưa phải kết quả kiểm tra độc lập.

Mẫu phân nhánh đã được tạo lại bằng `generate_branch_sample.py`: ảnh cũ có hai đầu mũi tên vẽ sai hình dạng tại nhánh vào hình chữ nhật. SVG đã sửa tương ứng; PNG mới dùng OpenCV, giữ tọa độ tâm và nhãn cạnh nhưng thay đổi cách vẽ chữ/nét. Bản cũ nằm trong `results/sample_before_arrow_fix/`. Ngay sau khi sửa dữ liệu (trước khi giới hạn vùng dò), xoay 3° và 10° đều đạt 9/9 hướng đúng; thu nhỏ đạt 6/9. Không dùng riêng sự tăng điểm do sửa ảnh mẫu để khẳng định thuật toán đã cải thiện.

Khi còn cạnh chưa rõ hướng, bộ dò thử ước lượng góc nghiêng chung từ các đoạn thẳng dài bằng Hough, trong khoảng ±15°. Chỉ khi các đoạn thẳng thống nhất góc nghiêng, chương trình mới xoay ảnh, dò lại ký hiệu và thử bổ sung hướng cho cạnh chưa rõ. Đây vẫn là phép thử trên ảnh tổng hợp, chưa chứng minh hiệu quả với ảnh chụp thực tế.

Cả `evaluate.py` và `benchmark.py` đều kiểm tra bộ nhãn trước khi xử lý: từ chối tập rỗng, ảnh có `labeled: false`, ID nút hoặc cạnh không hợp lệ, và nhãn hướng mâu thuẫn. Các bộ nhãn cũ không có trường `labeled` vẫn được chấp nhận.

Bốn ảnh phát triển gồm tuyến tính (3 nút/2 cạnh), phân nhánh (5 nút/4 cạnh), điều kiện (4 nút/3 cạnh), hai ký hiệu rời nhau (2 nút/0 cạnh). Bộ thực nghiệm tạo 7 biến thể mỗi ảnh, gồm xoay 90° để kiểm tra bố cục ngang; có hạt ngẫu nhiên cố định 41 để tái lập nhiễu.

Kết quả trên các biến thể này không phải độ chính xác tổng quát hay tập kiểm tra độc lập. Cần thu thập ảnh ngoài bộ phát triển và gán nhãn trước khi kết luận về hiệu quả thực tế.

Hệ thống hỗ trợ nền sáng hoặc tối khi mép ảnh đại diện cho nền, nét kín và bố cục ngang hoặc dọc đơn giản. Chế độ `--photo` đã được thử trên ảnh chụp mô phỏng và [một ảnh điện thoại thật chụp trọn trang](datasets/phone_real_flowchart/README.md): sơ đồ trên ảnh thật khớp nhãn khi bật `--remove-rules --hybrid-strokes`, nhưng ảnh đó đã dùng để chỉnh thuật toán. `--open-strokes` hỗ trợ một số sơ đồ nét đứt tương phản cao; vẫn có thể sai ở sơ đồ khác. Chưa nhận dạng chữ, nhánh YES/NO hoặc giao cắt phức tạp. Hướng mũi tên chỉ được ghi khi thấy hai cánh đầu mũi tên; cạnh còn lại giữ chưa rõ. Chu trình vô hướng chưa đủ để khẳng định vòng lặp điều khiển. Hình chữ nhật xoay nhiều và hình thoi có thể mơ hồ về hình học.

## 7. Công việc còn lại

1. **Kiểm tra ảnh điện thoại độc lập:** gán nhãn thêm lưu đồ chưa dùng để chỉnh thuật toán, đo đúng tâm, loại hình, cạnh và hướng. Một ảnh phát triển khớp đủ 14/14 nút và cạnh chưa đủ để suy rộng độ chính xác. [Ảnh giấy ô ly mới](datasets/new_handdrawn_flowchart/README.md) đã dùng để sửa thuật toán; nhãn nút và cạnh mới là bản nháp, chưa đủ để tính độ chính xác đồ thị.
2. **Trang giấy bị cắt và xoay:** `datasets/phone_real_er/IMG_3261.jpg` chưa có đủ mép để nắn tự động. Lệnh `--rotate 270 --crop 45 400 1325 640` trong [hướng dẫn riêng](datasets/phone_real_er/README.md) xử lý hướng và bỏ phần bàn phím. Bộ lọc ER cơ bản hiện còn 29 nút và 30 cạnh; bản nhãn nháp cần rà soát trước khi dùng để báo độ chính xác.
3. **Chiều mũi tên và chữ:** hai ảnh viết tay hiện nhận trực tiếp 4/5 và 9/11 hướng, không có hướng đảo; chữ trong nút, Yes/No và nhãn quan hệ chưa được đọc tự động.
4. **Độ bền trên ảnh mới:** đánh giá ảnh mờ, bóng đổ, các loại giấy và nét bút khác bằng bộ nhãn độc lập. Chế độ tự chọn tiền xử lý mới chỉ được đối chiếu trên vài sơ đồ đã có.
5. **Báo cáo bài tập và giao diện:** tổng hợp phương pháp, số liệu, ảnh lỗi và giới hạn; hoàn thiện giao diện sau khi các phép đo lõi ổn định.
