# Hai ảnh người dùng cung cấp

Hai file trong thư mục này được sao chép từ ảnh đính kèm của người dùng. Chúng đã được dùng để sửa thuật toán, vì vậy các con số dưới đây là kiểm tra hồi quy, không phải độ chính xác trên tập thử độc lập. Chữ viết tay, nhãn Đúng/Sai và nội dung bên trong ký hiệu chưa được OCR.

## Ảnh viết tay trên giấy ô ly

```sh
python3 main.py datasets/new_pair_validation/handwritten_grid.png --photo --uml --open-strokes --blue-ink --blue-ink-saturation 20 --infer-topology --output results/new_pair_handwritten_strong
```

Đối chiếu bằng mắt: 5 ký hiệu có viền (2 oval, 2 chữ nhật, 1 thoi), 4 **cặp nút** nối nhau và 1 dây riêng từ khối dưới quay về hình thoi theo đường ngoài bên trái. Kết quả hiện có đúng các số này. `result.json` lưu dây thứ hai tại `return_wires` vì đồ thị vô hướng thông thường chỉ giữ một cạnh cho mỗi cặp; `flow_edges.csv`, `flow_hypothesis.graphml` và `directed_connections.png` giữ cả hai chiều. Hướng đi trên dây quay lại là suy luận từ cấu trúc, chưa thấy đầu mũi tên rõ. Ngưỡng bão hòa 20 chỉ là lựa chọn cho ảnh này: ngưỡng mặc định 14 tạo thêm ký hiệu giả do lưới giấy.

## Ảnh lưu đồ vẽ trên máy

```sh
python3 main.py datasets/new_pair_validation/digital_flowchart.png --photo --uml --open-strokes --infer-topology --output results/new_pair_digital_open
```

Đối chiếu bằng mắt: 6 ký hiệu **có viền** và 6 cặp cạnh, gồm đường vòng từ hình thoi dưới về khối xử lý giữa. Kết quả hiện khớp những phần có viền. Dòng “Đưa ra giá trị k và kết thúc” ở dưới không có khung, nên chương trình không gán nó thành nút. Khối `k = k + 1` ở bên phải cũng không có đường ra trong ảnh. Vì vậy `flow_hypothesis.status = issues` là cảnh báo hợp lý về sơ đồ gốc, chưa phải lỗi nhận dạng hình.

`labels.json` ghi 4 cặp cạnh vô hướng và 5 cung trong `flow_edges`, trong đó `[3,4]` và `[4,3]` là hai dây khác nhau. `directed_edges` chỉ ghi đầu mũi tên nhìn thấy rõ. Có thể chấm lại bằng:

```sh
python3 evaluate.py --labels datasets/new_pair_validation/labels.json --photo --uml --open-strokes --blue-ink --blue-ink-saturation 20 --infer-topology --output results/new_pair_evaluation
```

Kết quả hiện khớp 5/5 cung trong `flow_edges`. Đây vẫn là phép chấm trên ảnh đã dùng phát triển thuật toán. Tâm nút trong `labels.json` lấy từ đầu ra rồi được đối chiếu trên ảnh, nên điểm định vị không phải phép kiểm tra độc lập. Cửa sổ gán nhãn chưa nhập được `flow_edges`; trường này cần sửa trực tiếp trong JSON. Kiểm tra hồi quy: `python3 -m unittest test_new_pair_validation -v`.

Thử bỏ `--blue-ink-saturation 20` để xem ví dụ lỗi: ngưỡng mặc định tạo 10 nút, chỉ 1 nút ghép được với nhãn và không khớp cung nào. Báo cáo `results/new_pair_evaluation_default_threshold/index.html` cùng `flow_direction_diagnostics.csv` liệt kê các cung thiếu và cung dự đoán gắn với nút không ghép được.
