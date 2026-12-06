"""Create the editable Word draft for the first three report sections."""
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt


OUT = Path(__file__).parent / 'Bao_cao_De_41_4_phan.docx'
doc = Document()
section = doc.sections[0]
section.page_width, section.page_height = Cm(21), Cm(29.7)
section.top_margin = section.bottom_margin = Cm(2.5)
section.left_margin, section.right_margin = Cm(3), Cm(2)
normal = doc.styles['Normal']
normal.font.name = 'Times New Roman'
normal.font.size = Pt(13)
normal.paragraph_format.line_spacing = 1.3
normal.paragraph_format.space_after = Pt(6)
for name, size in [('Title', 17), ('Heading 1', 15), ('Heading 2', 13)]:
    style = doc.styles[name]
    style.font.name = 'Times New Roman'
    style.font.size = Pt(size)
    style.font.bold = True


def para(value):
    p = doc.add_paragraph(value)
    p.paragraph_format.first_line_indent = Cm(.75)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def bullets(values):
    for value in values:
        p = doc.add_paragraph(value, style='List Bullet')
        p.paragraph_format.left_indent = Cm(.75)


title = doc.add_paragraph(style='Title')
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
title.add_run('BÁO CÁO BÀI TẬP LỚN\nĐỀ 41: NHẬN DẠNG KÝ HIỆU HOẶC SƠ ĐỒ ĐƠN GIẢN DỰA TRÊN ĐỒ THỊ')
para('Nội dung được trình bày theo bố cục trên bảng: Giới thiệu (bài toán), Cơ sở lý thuyết, Thuật toán đề xuất và Kết quả thực nghiệm và thảo luận.')

doc.add_heading('1. GIỚI THIỆU (BÀI TOÁN)', 1)
doc.add_heading('1.1. Bối cảnh và lý do chọn đề tài', 2)
para('Sơ đồ và lưu đồ được sử dụng để mô tả thuật toán, quy trình hoặc mối quan hệ giữa các thành phần. Một sơ đồ đơn giản thường gồm các ký hiệu hình học và các đường nối thể hiện quan hệ hoặc thứ tự thực hiện. Việc chuyển sơ đồ từ ảnh sang dữ liệu có cấu trúc giúp lưu trữ, tìm kiếm, chỉnh sửa và phân tích thuận tiện hơn.')
para('Với ảnh chụp giấy bằng điện thoại, sơ đồ có thể bị nghiêng, thiếu sáng, có bóng đổ, nền phức tạp hoặc nét vẽ không liền. Hình vẽ tay cũng không hoàn toàn đều như hình tạo bằng phần mềm. Những yếu tố đó khiến việc nhận dạng từng ký hiệu và xác định đường nối trở thành bài toán xử lý ảnh và thị giác máy tính có ý nghĩa thực tiễn.')
doc.add_heading('1.2. Phát biểu bài toán', 2)
para('Đầu vào là một ảnh chứa ký hiệu hoặc sơ đồ đơn giản. Đầu ra là tập ký hiệu được phát hiện, vị trí và loại của từng ký hiệu, các đường nối giữa chúng, cùng đồ thị biểu diễn cấu trúc sơ đồ. Với lưu đồ có mũi tên, chương trình cố gắng xác định chiều di chuyển của từng đường nối.')
para('Mỗi ký hiệu được xem là một đỉnh của đồ thị; mỗi đường nối giữa hai ký hiệu là một cạnh. Khi xác định được chiều mũi tên, cạnh đó trở thành cung có hướng. Cách biểu diễn này cho phép kiểm tra cấu trúc tổng thể thay vì chỉ phát hiện các hình rời rạc.')
doc.add_heading('1.3. Mục tiêu và phạm vi', 2)
bullets([
    'Đọc ảnh sơ đồ từ tệp, đặc biệt là ảnh chụp giấy bằng điện thoại.',
    'Tiền xử lý ảnh để giảm nhiễu, cải thiện độ rõ của nét và hiệu chỉnh phối cảnh khi cần.',
    'Phát hiện các ký hiệu phổ biến: hình bầu dục, hình chữ nhật và hình thoi.',
    'Xác định đường nối, hướng của đường nối và xây dựng đồ thị.',
    'Xuất ảnh đánh dấu và dữ liệu đồ thị để kiểm tra kết quả.'
])
para('Đề tài tập trung vào nhận dạng hình dạng và cấu trúc sơ đồ đơn giản. Nội dung chữ viết tay trong ký hiệu chưa được xem là điều kiện bắt buộc để xác định đúng đồ thị. Ảnh quá mờ hoặc có nhiều nét chồng lấn vẫn có thể cần người dùng kiểm tra lại.')

doc.add_heading('2. CƠ SỞ LÝ THUYẾT', 1)
doc.add_heading('2.1. Ảnh số và tiền xử lý', 2)
para('Ảnh số là ma trận các điểm ảnh. Ảnh màu thường có ba kênh, còn ảnh xám biểu diễn mức sáng bằng một giá trị trên mỗi điểm ảnh. Chuyển ảnh sang ảnh xám giúp đơn giản hóa việc tìm biên và nhị phân hóa. Trong trường hợp nét mực có màu đặc trưng, thông tin màu có thể được giữ lại để tách nét mực khỏi nền giấy.')
para('Tiền xử lý gồm giảm nhiễu, cải thiện tương phản, nhị phân hóa và hiệu chỉnh phối cảnh. Nhị phân hóa chuyển ảnh thành hai lớp nét và nền. Ngưỡng thích nghi có ích khi độ sáng thay đổi theo từng vùng. Hiệu chỉnh phối cảnh biến tờ giấy chụp xiên thành mặt phẳng gần chính diện, giúp đo hình dạng và vị trí ổn định hơn.')
doc.add_heading('2.2. Đường biên và đặc trưng hình học', 2)
para('Đường biên thể hiện sự thay đổi rõ rệt giữa nét vẽ và nền. Từ ảnh nhị phân hoặc ảnh biên, có thể tìm đường bao của các vùng ứng viên. Các đặc trưng thường dùng gồm diện tích, chu vi, tỷ lệ chiều rộng và chiều cao, số góc xấp xỉ, độ khép kín và vị trí tương đối.')
para('Hình bầu dục có đường bao cong; hình chữ nhật có các cạnh gần thẳng và các góc gần vuông; hình thoi có bốn cạnh nghiêng và thường biểu diễn điểm rẽ nhánh. Đối với hình vẽ tay, đường bao có thể hở hoặc méo. Vì vậy, một ký hiệu cần được đánh giá bằng nhiều đặc trưng và bằng quan hệ với các nét nối lân cận.')
doc.add_heading('2.3. Đường nối và hướng mũi tên', 2)
para('Đường nối có thể là đoạn thẳng hoặc gồm nhiều đoạn gấp khúc. Chương trình tìm các nét xuất phát gần biên ký hiệu và kéo dài đến ký hiệu khác. Mũi tên ở cuối đường nối cung cấp hướng. Nếu đầu mũi tên không rõ, hướng có thể được suy từ vị trí hoặc cấu trúc lưu đồ, nhưng cần đánh dấu đây là hướng suy đoán.')
doc.add_heading('2.4. Lý thuyết đồ thị', 2)
para('Đồ thị G = (V, E) gồm tập đỉnh V và tập cạnh E. Trong bài toán này, mỗi đỉnh lưu loại ký hiệu, tâm và hộp giới hạn. Mỗi cạnh lưu hai đầu mút tương ứng với hai ký hiệu được nối. Với lưu đồ có hướng, dùng tập cung A; cung (u, v) thể hiện luồng từ ký hiệu u sang ký hiệu v.')
para('Biểu diễn bằng đồ thị cho phép kiểm tra các thuộc tính như số nhánh đi ra từ nút điều kiện, khả năng đi từ điểm bắt đầu đến điểm kết thúc và sự tồn tại của chu trình. Các quy tắc này hỗ trợ phát hiện kết quả nhận dạng bất thường.')

doc.add_heading('3. THUẬT TOÁN ĐỀ XUẤT', 1)
doc.add_heading('3.1. Tổng quan', 2)
para('Quy trình đề xuất gồm: đọc ảnh, tiền xử lý, phát hiện ký hiệu, tìm đường nối, xác định hướng và dựng đồ thị. Chương trình sử dụng nhiều cách xử lý ảnh để tạo các phương án nhận dạng. Khi các phương án hình học chưa đủ rõ, một mô hình nhận dạng sơ đồ cục bộ có thể tạo giả thuyết bổ sung. Kết quả cuối cùng vẫn được kiểm tra theo vị trí nét vẽ và cấu trúc đồ thị.')
doc.add_heading('3.2. Các bước xử lý', 2)
steps = [
    ('Bước 1 – Đọc ảnh:', 'Kiểm tra tệp đầu vào và ghi nhận kích thước ảnh gốc.'),
    ('Bước 2 – Chuẩn hóa ảnh:', 'Phát hiện vùng giấy, hiệu chỉnh phối cảnh, giảm nhiễu và cân bằng độ sáng khi cần.'),
    ('Bước 3 – Tách nét:', 'Tạo ảnh nhị phân bằng ngưỡng thông thường hoặc ngưỡng thích nghi. Với mực xanh, tách màu mực để giảm ảnh hưởng của nền và hình in mờ.'),
    ('Bước 4 – Phát hiện ký hiệu:', 'Tìm đường bao, đoạn thẳng và vùng khép kín; tính đặc trưng hình học; phân loại bầu dục, chữ nhật, hình thoi hoặc chưa xác định.'),
    ('Bước 5 – Truy đường nối:', 'Kiểm tra nét giữa các hộp ký hiệu, kể cả đường gấp khúc; tránh nối hai ký hiệu chỉ vì chúng nằm gần nhau.'),
    ('Bước 6 – Xác định hướng:', 'Ưu tiên hướng theo đầu mũi tên quan sát được; nếu không rõ thì suy theo cấu trúc và ghi nhận mức độ chắc chắn.'),
    ('Bước 7 – Dựng và kiểm tra đồ thị:', 'Tạo đỉnh từ ký hiệu, tạo cạnh hoặc cung từ đường nối, kiểm tra nút bắt đầu, nút kết thúc và các nhánh.'),
    ('Bước 8 – Xuất kết quả:', 'Lưu dữ liệu đồ thị và ảnh đánh dấu để người dùng đối chiếu với ảnh gốc.'),
]
for label, detail in steps:
    p=doc.add_paragraph(style='List Number')
    p.add_run(label + ' ').bold=True
    p.add_run(detail)
doc.add_heading('3.3. Giả mã thuật toán', 2)
for line in [
    'Đầu vào: ảnh sơ đồ I',
    'Đầu ra: đồ thị G và ảnh đánh dấu',
    'I₁ ← tiền xử lý và hiệu chỉnh ảnh I',
    'B ← tách nét vẽ từ I₁',
    'V ← phát hiện và phân loại các ký hiệu trong B',
    'E ← truy các đường nối giữa các ký hiệu trong V',
    'A ← xác định hướng cho các cạnh có đủ bằng chứng',
    'G ← tạo đồ thị từ V, E và A',
    'Kiểm tra cấu trúc G; xuất G và ảnh đánh dấu'
]:
    p=doc.add_paragraph(line)
    p.paragraph_format.left_indent=Cm(1)
doc.add_heading('3.4. Đánh giá và giới hạn', 2)
para('Kết quả có thể được đánh giá theo số ký hiệu tìm đúng, loại ký hiệu đúng, sai lệch vị trí, số cạnh đúng và số cung đúng hướng. Ảnh dùng để điều chỉnh thuật toán phải được tách khỏi ảnh kiểm thử độc lập khi báo cáo độ chính xác. Phương pháp có thể giảm hiệu quả khi nét quá nhạt, các đường chồng lấn hoặc tờ giấy bị che khuất.')

doc.add_heading('4. KẾT QUẢ THỰC NGHIỆM VÀ THẢO LUẬN', 1)
doc.add_heading('4.1. Cơ sở dữ liệu', 2)
para('Bộ ảnh được sử dụng trong phần này gồm ba ảnh lưu đồ vẽ tay do người dùng chụp bằng điện thoại: anht5.jpg, anht6.jpg và anht7.jpg. Mỗi ảnh được gán nhãn thủ công gồm vị trí tâm và loại ký hiệu, các cặp ký hiệu có nối với nhau, cùng chiều của các cung. Bộ nhãn ảnh 5 và ảnh 6 nằm trong datasets/phone_holdout_3/labels.json; bộ nhãn ảnh 7 nằm trong datasets/phone_holdout_4/labels.json.')
table=doc.add_table(rows=1, cols=4)
table.style='Table Grid'
for cell,value in zip(table.rows[0].cells,['Ảnh','Đặc điểm chính','Ký hiệu gán nhãn','Cung gán nhãn']): cell.text=value
for row in [
    ('anht5.jpg','Giấy trắng; sơ đồ mực xanh đậm và hình rất nhạt xuyên từ mặt sau.','7','7'),
    ('anht6.jpg','Giấy trắng trên nền vải đỏ; lưu đồ nhiều nhánh và điểm hợp dòng.','9','11'),
    ('anht7.jpg','Giấy trắng trên nền vải đỏ; một hình thoi có ba nhánh ra.','6','7'),
]:
    for cell,value in zip(table.add_row().cells,row): cell.text=value
para('Khi gán nhãn, các hình quá nhạt xuyên giấy ở ảnh 5 không được tính là ký hiệu của sơ đồ chính; các điểm hợp dòng không có khung ở ảnh 6 không được tính thành ký hiệu. Cách quy định này giúp đánh giá đúng đối tượng cần nhận dạng.')
doc.add_heading('4.2. Kết quả thực nghiệm', 2)
para('Một ký hiệu được tính là khớp khi tâm dự đoán nằm trong khoảng sai lệch không quá 2% cạnh ngắn của ảnh so với tâm gán nhãn. Loại ký hiệu được tính đúng trên các ký hiệu đã ghép cặp. Một cung được tính đúng khi cả hai đầu mút và chiều nối đều trùng với nhãn. Các cột trong bảng lần lượt ghi số tâm khớp, số loại đúng trên ký hiệu đã ghép, số cặp cạnh đúng và số cung đúng hướng.')
table=doc.add_table(rows=1,cols=6)
table.style='Table Grid'
for cell,value in zip(table.rows[0].cells,['Ảnh, giai đoạn','Tâm khớp','Loại đúng','Cạnh đúng','Cung đúng hướng','Ghi chú']): cell.text=value
for row in [
    ('Ảnh 5, lần đầu','0/7','0/7','0/7','0/7','Mô hình bám nhầm hình xuyên giấy.'),
    ('Ảnh 5, sau chỉnh','7/7','7/7','7/7','7/7','Dò viền và dây mực xanh.'),
    ('Ảnh 6, mô hình lần đầu','8/9','5/8','9/11','9/11','Chưa khớp hoàn toàn.'),
    ('Ảnh 6, sau chỉnh','9/9','9/9','11/11','11/11','Sửa hộp bắt đầu, loại hình và cung theo nét mực.'),
    ('Ảnh 7, lần đầu','6/6','5/6','7/7','7/7','Nhầm hình kết thúc là hình thoi.'),
    ('Ảnh 7, sau chỉnh','6/6','6/6','7/7','7/7','Sửa loại nút cuối theo viền bầu dục.'),
]:
    for cell,value in zip(table.add_row().cells,row): cell.text=value
para('Ở lần chạy tự động đầu của ảnh 6, phương án hình học được chọn tìm 12 ký hiệu, phần lớn nằm trên nền vải đỏ ngoài tờ giấy; không có tâm nào trong 9 tâm gán nhãn khớp. Sau khi thêm kiểm tra màu nền, chương trình chuyển sang phương án mô hình. Hàng “Ảnh 6, mô hình lần đầu” trong bảng thể hiện kết quả của phương án mô hình trước khi chỉnh, không phải kết quả của lần chọn tự động đầu.')
para('Ảnh 5 cho thấy việc dựa vào cấu trúc sơ đồ chung có thể bị đánh lừa khi ảnh có hình mờ xuyên giấy. Phép tách màu mực và dò viền của từng ký hiệu giúp chương trình tập trung vào sơ đồ chính. Ảnh 7 cho thấy vị trí và các cung có thể đúng trong khi loại ký hiệu vẫn sai; việc kiểm tra đường viền bầu dục đã sửa lỗi ở nút kết thúc.')
para('Các kết quả sau chỉnh của cả ba ảnh là kết quả sau khi đã xem ảnh và điều chỉnh thuật toán. Chúng cho thấy chương trình xử lý được các trường hợp cụ thể này, chưa phải tỷ lệ chính xác trên ảnh mới độc lập. Để đánh giá khả năng tổng quát, cần bổ sung ảnh chụp mới chưa tham gia quá trình chỉnh ngưỡng hoặc quy tắc nhận dạng.')

for image_path, caption in [
    (Path(__file__).parent/'results/phone_holdout_3_img5_blue_graph/blue_ink_graph.png',
     'Hình 4.1. Kết quả phát hiện ký hiệu và cung trên ảnh anht5.jpg sau khi điều chỉnh.'),
    (Path(__file__).parent/'results/phone_holdout_4_anht7_final/model/symbol_preview.png',
     'Hình 4.2. Kết quả nhận dạng trên ảnh anht7.jpg sau khi sửa loại ký hiệu cuối.'),
]:
    if image_path.exists():
        doc.add_picture(str(image_path),width=Cm(10))
        p=doc.add_paragraph(caption)
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER

doc.save(OUT)
print(OUT)
