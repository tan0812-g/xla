"""Bổ sung mô tả công nghệ và thuật toán vào báo cáo Đề 41."""

from pathlib import Path

from docx import Document


REPORT = Path(__file__).with_name("Bao_cao_De_41_4_phan.docx")
MARKER = "3.4. Công nghệ và công cụ sử dụng"


def main() -> None:
    doc = Document(REPORT)
    if any(p.text == MARKER for p in doc.paragraphs):
        raise SystemExit("Báo cáo đã có phần thuật toán bổ sung.")
    anchor = next(p for p in doc.paragraphs if p.text == "3.4. Đánh giá và giới hạn")

    def add(text: str, style: str = "Normal") -> None:
        paragraph = doc.add_paragraph(text, style=style)
        anchor._p.addprevious(paragraph._p)

    add(MARKER, "Heading 2")
    add("Ngôn ngữ và môi trường: Python 3 là ngôn ngữ chính. Chương trình chạy qua dòng lệnh (main.py, recognize_auto.py, batch.py, evaluate.py) hoặc giao diện máy tính dùng Tkinter/ttk (gui.py, annotate.py). Tkinter còn hỗ trợ gán nhãn thủ công; threading và queue giúp giao diện không bị treo khi xử lý ảnh. Trình duyệt dùng để xem báo cáo HTML, không phải nơi thực hiện nhận dạng.")
    add("Thư viện bắt buộc trong requirements.txt: OpenCV (cv2) xử lý ảnh, tìm contour, thành phần liên thông, nắn phối cảnh và vẽ kết quả; NumPy biểu diễn ma trận ảnh, tọa độ và tính toán hình học; NetworkX lưu, duyệt và kiểm tra đồ thị; python-docx tạo/chỉnh sửa tài liệu Word. Thư viện chuẩn Python còn được dùng cho tệp, JSON, CSV, HTML, tiến trình ngoài và giao diện. Không có bước huấn luyện mô hình học sâu trong tuyến nhận dạng hình học.")
    add("Công cụ tùy chọn: trên macOS, sips chuyển HEIC/HEIF thành PNG trước khi OpenCV đọc. Khi bật chế độ mô hình cho ảnh khó, llama.cpp (llama-mtmd-cli) chạy cục bộ mô hình thị giác Tadpole 0.8B bản GGUF Q4_K_M, định danh Srinjoy99/tadpole-0.8b-GGUF:Q4_K_M. Đây là một phương án đề xuất bổ sung, không phải thư viện bắt buộc cho mọi ảnh. Mô hình xuất DGM gồm ký hiệu, hộp tọa độ, chữ và quan hệ; chương trình phân tích DGM rồi kiểm tra lại hộp, điểm nhập nhánh và cạnh. Dự đoán chữ hoặc đường nối của mô hình có thể sai.")
    add("Định dạng dữ liệu: ảnh đầu vào có thể là JPEG, PNG, WebP và HEIC/HEIF trên macOS; kết quả gồm PNG đánh dấu, result.json/decision.json, GraphML, CSV đánh giá và báo cáo HTML. Nhãn đối chiếu nằm trong labels.json. Chương trình không dùng một dịch vụ OCR riêng để đọc chữ trong ký hiệu; chữ mô hình đọc được chỉ là giả thuyết và không phải cơ sở duy nhất để chấm đồ thị.")
    add("Công cụ trình bày và nhập liệu: report_html.py tạo trang HTML có CSS để xem ảnh và số liệu trong trình duyệt; các tệp JSON/CSV được ghi bằng thư viện chuẩn Python. import_pdf.swift là tiện ích Swift phụ trợ để nhập trang PDF phục vụ bộ ảnh, không nằm trong tuyến nhận dạng ảnh khi người dùng chạy gui.py hoặc main.py.")

    add("3.5. Đọc và chuẩn hóa ảnh đầu vào", "Heading 2")
    add("Hàm read_image trong image_io.py giải mã ảnh bằng OpenCV thành ma trận BGR 8 bit. JPEG tuân theo EXIF Orientation; PNG/TIFF có alpha được ghép lên nền trắng và ảnh 16 bit được quy đổi về 8 bit. Với HEIC/HEIF, chương trình gọi sips để chuyển tạm sang PNG. Nếu người dùng chọn xoay/cắt, ảnh được biến đổi trước khi nhận dạng và tọa độ nhãn đánh giá được đổi tương ứng.")
    add("Ở chế độ ảnh chụp (--photo), photo.py tìm vùng giấy bằng cả ngưỡng sáng Otsu và biên Canny, lấy contour lớn có bốn góc hợp lệ hoặc hình chữ nhật bao phù hợp. Bốn góc được sắp theo thứ tự, tính phép biến đổi phối cảnh bằng getPerspectiveTransform và nắn ảnh bằng warpPerspective. Nếu không tìm được trang, ảnh vẫn được xử lý nhưng ghi page_rectified=false. Ảnh quá lớn được thu nhỏ; nền sáng biến thiên được ước lượng bằng GaussianBlur rồi chuẩn hóa bằng phép chia ảnh. Chương trình tính độ nét từ phương sai Laplacian trên vùng biên để đưa cảnh báo mờ; cảnh báo này không phải kết luận ảnh chắc chắn mờ.")

    add("3.6. Nhị phân hóa và tách nét", "Heading 2")
    add("Hàm preprocess trong main.py đổi ảnh BGR sang xám, nhìn trung vị pixel ở viền ảnh để chọn nét tối trên nền sáng hoặc nét sáng trên nền tối. Mặc định ảnh được làm mờ Gaussian 5×5 rồi chọn ngưỡng Otsu toàn cục. Tùy chọn --adaptive dùng ngưỡng Gaussian cục bộ (khối 51, hằng số 8) cho ảnh sáng không đều; --close-gaps dùng phép đóng hình thái học 3×3 để nối khe nhỏ. Các chế độ này là các lựa chọn xử lý, không được cộng dồn bừa bãi vì đóng khe có thể làm dính những nét không liên quan.")
    add("Với bút xanh trên giấy kẻ, photo.py có thể chuyển ảnh sang HSV và lọc dải màu xanh/tím cùng ngưỡng bão hòa để tách mực khỏi dòng kẻ nhạt. Một nhánh khác dò màu xanh bằng hình học ở blue_ink_geometry.py. Với nét đứt hoặc viền hở, open_strokes.py dò từng nét và bổ sung ứng viên hình thay vì yêu cầu đường bao khép kín. Ảnh số có hộp tô màu được xử lý riêng trong filled_diagrams.py; sơ đồ số nhỏ có thể phóng to và dùng digital_routes.py để lần đường gấp khúc, mũi tên thẳng hoặc các nhánh dùng chung dây.")

    add("3.7. Phát hiện và phân loại ký hiệu", "Heading 2")
    add("Tuyến hình học chính dùng cv2.findContours với cấu trúc phân cấp để lấy các vùng ứng viên, loại contour quá nhỏ so với diện tích ảnh, rồi tính boundingRect, diện tích và tâm. cv2.approxPolyDP xấp xỉ đa giác theo chu vi: bốn góc được phân biệt thành chữ nhật hoặc hình thoi bằng góc giữa các cạnh và độ nghiêng; vùng có nhiều điểm biên cong và tỷ lệ lấp đầy phù hợp được gán là bầu dục; trường hợp khác là unknown. Kết quả mỗi nút lưu id, shape, bbox, center và area. Các chế độ UML và ER có bộ lọc riêng vì khung tài liệu, thực thể, thuộc tính và quan hệ có hình học khác lưu đồ cơ bản.")
    add("Các bước hiệu chỉnh chỉ áp dụng khi đúng ngữ cảnh: ghép ký hiệu quá trình định sẵn, phân loại lại hộp rộng, nhận diện khối bo góc bắt đầu/kết thúc, dò hình thoi bị dây chạm viền và sửa bầu dục viết tay. Nếu --node-hints được dùng, hộp ký hiệu do người gán được thay cho bộ dò tự động; kết quả phải được hiểu là dựng đồ thị có hỗ trợ thủ công.")

    add("3.8. Truy đường nối và dựng đồ thị", "Heading 2")
    add("Hàm build_graph trong recognition.py tạo một đỉnh NetworkX cho mỗi ký hiệu. Nó xóa vùng hộp ký hiệu kèm lề khỏi ảnh nhị phân để phần còn lại chủ yếu là nét dây, sau đó tìm thành phần liên thông 8 hướng bằng connectedComponentsWithStats. Thành phần quá nhỏ bị loại. Với mỗi nét, chương trình tính khoảng cách từ pixel nét đến từng hộp: nét chạm gần đúng hai hộp tạo một cạnh; nét chạm nhiều hộp được rút thành cây khung theo khoảng cách tâm để tránh nối mọi cặp một cách tùy ý. Cạnh ban đầu là vô hướng vì có dây chưa rõ mũi tên.")
    add("Các trường hợp đặc biệt được kiểm tra bằng chứng nét: open_strokes.py lần đoạn thẳng, góc gấp và nhánh hồi tiếp; digital_routes.py lần tuyến trên ảnh số; filled_diagrams.py tách các vùng màu và điểm nhập nhánh; blue_ink_geometry.py xét nét xanh; er_graph.py lọc cạnh theo cấu trúc ER cơ bản. Đối với đồ thị đỉnh–cạnh có nhiều dây song song hoặc vòng tự nối, detect_edge_instances đếm từng thành phần dây riêng để không mất số lượng cạnh khi NetworkX Graph gộp cặp đỉnh.")

    add("3.9. Xác định hướng và kiểm tra cấu trúc", "Heading 2")
    add("direction.py xét vùng gần hai đầu mỗi cạnh để tìm hình dạng đầu mũi tên. Với cạnh ngang, ảnh và tọa độ được quay tạm để dùng cùng phép kiểm tra như cạnh dọc; cạnh gấp khúc được kiểm tra thêm quanh phía bên của nút. Chỉ khi thấy bằng chứng ở một đầu, cạnh được ghi direction=arrowhead và xác định from/to. Nếu cả hai đầu đều không rõ hoặc đều có dấu hiệu mũi tên, direction=unknown. Một số trường hợp ảnh nghiêng được thử nắn hướng để kiểm tra lại.")
    add("Khi bật suy hướng theo cấu trúc (--infer-topology), chương trình có thể dùng vị trí trên trang, nút hình thoi, chu trình hoặc dây hồi tiếp để đề xuất flow_from/flow_to. Trường direction_basis/flow_basis phân biệt hướng nhìn thấy từ đầu mũi tên với hướng suy từ graph_topology; xung đột được giữ để người dùng xem. Với ER, hướng được đặt unknown vì quan hệ ER cơ bản không mặc định là luồng điều khiển. graph_analysis.py dùng NetworkX để xét liên thông, bậc đỉnh, chu trình, nhánh, điểm bắt đầu/kết thúc và quy tắc lưu đồ; cảnh báo cấu trúc không tự chứng minh ảnh đã được nhận dạng đúng.")

    add("3.10. Tự chọn phương án và mô hình tùy chọn", "Heading 2")
    add("recognize_auto.py gọi try_new_image.py để chạy các chế độ phù hợp với ảnh: Otsu, ngưỡng thích nghi, nối khe, nét hở, mực xanh, ảnh số hoặc vùng tô màu. Các phương án được so theo số ký hiệu/cạnh, tính liên thông, dấu hiệu hướng và mức đồng thuận hình học. Nếu không có phương án đủ tin cậy và người dùng cho phép dùng mô hình, vlm_recognize.py chạy Tadpole qua llama-mtmd-cli để tạo giả thuyết DGM. Hộp ký hiệu và cung mô hình được chuyển thành đồ thị và kiểm tra lại trên ảnh. Quyết định lưu backend, mode, status và lý do trong decision.json; trường hợp mơ hồ được đánh dấu cần xem thủ công, không tuyên bố đã nhận dạng chính xác.")

    add("3.11. Xuất kết quả và đánh giá", "Heading 2")
    add("main.py lưu ảnh gốc sau chuẩn hóa, ảnh nhị phân, hộp ký hiệu, đường nối và đồ thị; báo cáo HTML cho phép đối chiếu từng bước với ảnh nguồn. JSON/GraphML lưu cấu trúc máy đọc được. evaluate.py đối chiếu với labels.json: ghép ký hiệu theo khoảng cách tâm, sau đó tính loại hình đúng, cạnh đúng và cung đúng hướng; benchmark.py chạy các biến thể trên ảnh có nhãn. Cần gán nhãn trước khi chạy đánh giá và tách ảnh dùng chỉnh thuật toán khỏi ảnh kiểm thử độc lập.")
    add("Giả mã chi tiết: (1) I ← đọc và chuẩn hóa ảnh; (2) nếu là ảnh chụp, thử tìm bốn góc giấy, nắn phối cảnh và cân bằng sáng; (3) với từng chế độ hợp lệ, B ← nhị phân hóa/tách mực; V ← lọc contour hoặc nét hở rồi phân loại hình; (4) xóa vùng V khỏi B, tìm các thành phần dây và tạo E từ những hộp mà mỗi dây chạm tới; (5) A ← tìm đầu mũi tên trên E, giữ unknown nếu thiếu bằng chứng; (6) G ← dựng đồ thị và kiểm tra cấu trúc; (7) so các phương án, thử mô hình cục bộ khi cần và được bật; (8) lưu ảnh, JSON/GraphML, báo cáo và trạng thái cần kiểm tra. Đây là luồng tổng quát: mỗi loại sơ đồ có nhánh chuyên biệt nêu ở trên.")

    anchor.text = "3.12. Đánh giá và giới hạn"
    doc.save(REPORT)


if __name__ == "__main__":
    main()
