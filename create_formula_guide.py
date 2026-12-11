"""Explain the formulas used by the diagram recognizer in editable Word files."""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


ROOT = Path(__file__).parent
REPORT = ROOT / 'Bao_cao_De_41_4_phan.docx'
GUIDE = ROOT / 'Giai_thich_cong_thuc_De_41.docx'
MARKER = 'PHỤ LỤC A. CÁC CÔNG THỨC SỬ DỤNG TRONG CHƯƠNG TRÌNH'

# Formula, notation and code references are deliberately kept together.
# OpenCV formulas describe the library operation; the project calls the API
# and does not claim to implement Otsu, Canny or a homography solver by hand.
GROUPS = [
    ('A. Tiền xử lý ảnh', [
        ('1. Lọc Gaussian',
         'Iₛ(x,y) = ∑ᵢ∑ⱼ Gσ(i,j) · I(x−i,y−j)',
         'I là ảnh xám đầu vào; Gσ là bộ lọc Gaussian; Iₛ là ảnh sau làm mờ. '
         'Tổng là phép chập trên vùng lân cận điểm ảnh.',
         'main.py gọi GaussianBlur với cửa sổ 5×5 trước Otsu; photo.py dùng 7×7 khi tìm mép giấy.',
         'Giảm nhiễu hạt trước khi tìm ngưỡng hoặc viền. Cửa sổ lớn quá có thể làm mất nét mảnh.'),
        ('2. Ngưỡng Otsu',
         't* = arg maxₜ [ω₀(t)·ω₁(t)·(μ₀(t)−μ₁(t))²]',
         't là ngưỡng thử; ω₀, ω₁ là tỷ lệ pixel của hai lớp; μ₀, μ₁ là mức xám trung bình '
         'của từng lớp. Chọn ngưỡng làm hai lớp tách biệt nhất.',
         'main.py gọi cv2.threshold với THRESH_OTSU. Nền ở mép ảnh quyết định đảo trắng/đen.',
         'Bài dùng Otsu để tách nét sơ đồ khỏi nền trên ảnh có độ sáng tương đối đồng đều.'),
        ('3. Ngưỡng thích nghi Gaussian',
         'T(x,y) = ∑ᵢ∑ⱼ w(i,j)·I(x+i,y+j) − C;  C = 8',
         'w(i,j) là trọng số Gaussian trong cửa sổ quanh (x,y); T(x,y) thay đổi theo vị trí. '
         'Pixel được tách theo T(x,y), có thể đảo màu theo nền.',
         'main.py gọi adaptiveThreshold với cửa sổ 51×51 và C=8 khi bật adaptive.',
         'Hợp với ảnh chụp bị sáng tối không đều; kết quả vẫn có thể nhiễu khi nền giấy có vạch.'),
        ('4. Phép đóng hình thái học',
         'B • K = (B ⊕ K) ⊖ K',
         'B là ảnh nhị phân, K là phần tử cấu trúc; ⊕ là giãn, ⊖ là co. '
         'Phép đóng nối các khe hở nhỏ trong đường nét.',
         'main.py dùng MORPH_CLOSE với K là ma trận 3×3 khi bật close_gaps.',
         'Giúp liền viền hoặc dây bị đứt ngắn; nếu lạm dụng có thể dính hai nét khác nhau.'),
        ('5. Chuẩn hóa ánh sáng',
         'I꜀(x,y) = clip(255 · I(x,y) / max(B(x,y),1), 0, 255)',
         'B là nền sáng ước lượng bằng GaussianBlur cỡ lớn; I꜀ là ảnh đã cân bằng sáng.',
         'photo.py gọi cv2.divide(gray, background, scale=255) khi vùng sáng thay đổi mạnh '
         'hoặc đã nắn trang.',
         'Nền giấy sáng không đều được chia theo độ sáng nền cục bộ để nét mực nổi rõ hơn.'),
        ('6. Biến đổi phối cảnh',
         'u = (h₁₁x+h₁₂y+h₁₃)/(h₃₁x+h₃₂y+1);  '
         'v = (h₂₁x+h₂₂y+h₂₃)/(h₃₁x+h₃₂y+1)',
         '(x,y) là điểm trên ảnh chụp; (u,v) là điểm sau nắn; các hᵢⱼ thuộc ma trận H '
         'tính từ bốn góc tờ giấy.',
         'photo.py dùng getPerspectiveTransform và warpPerspective khi phát hiện đủ bốn góc.',
         'Mục đích là đưa tờ giấy chụp xiên về gần hình chữ nhật nhìn thẳng. '
         'Nếu không tìm được góc, chương trình ghi page_rectified=false.'),
        ('7. Chỉ số độ nét tham khảo',
         'F = Var(∇²I) trên các pixel thuộc vùng biên',
         '∇²I là đáp ứng Laplacian của ảnh; Var là phương sai trên vùng cạnh được Canny chọn.',
         'photo.py tính Laplacian(...).var() để đưa cảnh báo ảnh có thể mờ.',
         'F thấp thường gợi ý mất nét, nhưng đây chỉ là chỉ số cảnh báo, không phải phép chấm đúng sai.'),
    ]),
    ('B. Phát hiện và phân loại ký hiệu', [
        ('8. Tâm và tỷ lệ hộp',
         'cₓ = x + w/2;  cᵧ = y + h/2;  r = w/h',
         '(x,y,w,h) là hộp bao ký hiệu; (cₓ,cᵧ) là tâm; r là tỷ lệ rộng/cao.',
         'recognition.py lấy boundingRect, lưu bbox và center; nhiều quy tắc xét r.',
         'Tâm dùng để ghép nhãn và dựng đồ thị; r giúp phân biệt hộp rộng với hình gần vuông.'),
        ('9. Tỷ lệ lấp đầy',
         'f = Acontour / (w·h)',
         'Acontour là diện tích contour; w·h là diện tích hộp bao. f không có đơn vị.',
         'recognition.py và filled_diagrams.py dùng f để hỗ trợ phân biệt bầu dục, '
         'chữ nhật và hình thoi.',
         'Hình thoi thường chiếm phần nhỏ hơn trong hộp bao so với hình chữ nhật; '
         'ngưỡng còn tùy chế độ và chất lượng viền.'),
        ('10. Xấp xỉ đa giác theo chu vi',
         'ε = αP;  α = 0,02 (bộ dò chính)',
         'P là chu vi contour; ε là sai số cho phép khi rút bớt điểm trên đường bao.',
         'recognition.py gọi approxPolyDP với 0,02×chu vi; một số nhánh riêng dùng 0,025.',
         'Sau rút gọn, bốn đỉnh gợi ý chữ nhật/hình thoi; nhiều đỉnh cong gợi ý bầu dục.'),
        ('11. Góc giữa hai cạnh',
         'cos θ = (a · b) / (||a||·||b||)',
         'a và b là vectơ hai cạnh liền nhau; θ là góc giữa chúng. '
         'Với góc vuông, |cos θ| gần 0.',
         'recognition.py tính cos của bốn cặp cạnh và độ lệch so với trục ảnh.',
         'Bốn góc gần 90° và cạnh gần song song trục gợi ý hình chữ nhật; '
         'bốn cạnh nghiêng gợi ý hình thoi.'),
        ('12. Tách mực xanh trong HSV',
         'M(x,y)=1 nếu 108≤H≤150, 14≤S≤255, 0≤V≤230; ngược lại M(x,y)=0',
         'H là sắc độ, S là độ bão hòa, V là độ sáng; M là mặt nạ mực xanh/tím.',
         'photo.py lọc HSV ở chế độ blue_ink; ngưỡng S có thể chỉnh thay cho giá trị 14.',
         'Màu mực có độ bão hòa giúp tách nét bút khỏi dòng kẻ nhạt. '
         'Đây là quy tắc cho ảnh phù hợp, không phải công thức áp dụng cho mọi ảnh.'),
    ]),
    ('C. Tìm đường nối và dựng đồ thị', [
        ('13. Khoảng cách từ pixel dây đến hộp ký hiệu',
         'd = √(dₓ²+dᵧ²),  dₓ=max(xmin−x, x−xmax, 0),  dᵧ=max(ymin−y, y−ymax, 0)',
         '(x,y) là pixel thuộc thành phần dây; [xmin,xmax]×[ymin,ymax] là hộp ký hiệu. '
         'Nếu pixel nằm trong hình chiếu hộp theo một trục, khoảng cách trục đó bằng 0.',
         'recognition.py so d² với bán kính reach² để xác định dây ở gần hộp nào.',
         'Một thành phần dây gần hai hộp tạo cạnh; nếu gần nhiều hộp, '
         'chương trình chọn quan hệ nối phù hợp thay vì nối mọi cặp.'),
        ('14. Đồ thị và ma trận kề',
         'G=(V,E);  Aᵢⱼ=1 nếu (i,j)∈E, ngược lại Aᵢⱼ=0;  deg(i)=∑ⱼAᵢⱼ',
         'V là tập ký hiệu, E là tập cặp nối, A là ma trận kề; deg(i) là số cạnh '
         'liên quan đến ký hiệu i trong đồ thị đơn vô hướng.',
         'main.py dùng NetworkX Graph và xuất adjacency.csv; graph_analysis.py tính bậc, '
         'liên thông và chu trình.',
         'Đỉnh là ký hiệu; cạnh là dây nối. Bậc lớn có thể cho thấy điểm phân nhánh.'),
        ('15. Hướng mũi tên và cung',
         'a=(u,v) nghĩa là luồng đi từ u tới v',
         'u là ký hiệu trước đầu mũi tên, v là ký hiệu nằm ở phía đầu mũi tên.',
         'direction.py tìm dấu đầu mũi tên gần cổng nối. Nếu không đủ dấu hiệu, '
         'direction=unknown; hướng suy từ bố cục được ghi riêng.',
         'Khi báo cáo, phải phân biệt hướng nhìn thấy trên ảnh với hướng chương trình suy luận.'),
    ]),
    ('D. Đánh giá với nhãn thủ công', [
        ('16. Ghép ký hiệu theo vị trí',
         'd(cₚ,cₜ)=√[(xₚ−xₜ)²+(yₚ−yₜ)²] ≤ τ;  τ=0,02·min(W,H)',
         'cₚ là tâm dự đoán, cₜ là tâm nhãn; W,H là kích thước ảnh; τ là sai lệch '
         'tối đa để hai nút được xem là cùng ký hiệu.',
         'evaluate.py ghép một đối một với NetworkX: tối đa số cặp khớp, '
         'sau đó ưu tiên tổng khoảng cách nhỏ.',
         'Ví dụ ảnh 1000×800 pixel có τ=16 pixel. Vị trí khớp chưa đồng nghĩa loại hình đúng.'),
        ('17. Precision và recall của ký hiệu',
         'Precisionₙ = Nkhớp/Ndự_đoán;  Recallₙ = Nkhớp/Nnhãn',
         'Nkhớp là số ký hiệu ghép được; Ndự_đoán là số ký hiệu máy tìm; '
         'Nnhãn là số ký hiệu người gán.',
         'evaluate.py cộng số lượng trên tất cả ảnh rồi tính hai tỷ lệ.',
         'Precision thấp gợi ý ký hiệu thừa; recall thấp gợi ý bỏ sót ký hiệu.'),
        ('18. Độ đúng loại ký hiệu',
         'Accuracyloại = Nđúng_loại / Nkhớp',
         'Nđúng_loại là số cặp nút khớp tâm và cùng loại hình, ví dụ cùng là diamond.',
         'evaluate.py tính chỉ số này trên các nút đã ghép.',
         'Chỉ số này trả lời câu hỏi máy có gọi đúng tên hình hay không; '
         'nút bị bỏ sót được phản ánh ở recall ký hiệu.'),
        ('19. Precision và recall của cặp nối',
         'Precisionₑ = Eđúng/Edự_đoán;  Recallₑ = Eđúng/Enhãn',
         'Cặp nối vô hướng được so sau khi đã ghép ID nút. Eđúng là số cặp '
         'trùng nhãn; thứ tự hai đầu không ảnh hưởng ở bước này.',
         'evaluate.py chấm cạnh vô hướng; hướng luồng được chấm riêng.',
         'Hai nút đều đúng vẫn có thể nối sai; vì vậy cần xem chỉ số cạnh riêng.'),
        ('20. Precision và recall của hướng',
         'Precisionₐ = Ađúng/Adự_đoán;  Recallₐ = Ađúng/Anhãn',
         'A là tập cung có thứ tự (u,v). Hướng sai được tính khác với đúng cặp nhưng '
         'đảo ngược chiều.',
         'evaluate.py chỉ chấm khi labels.json có directed_edges hoặc flow_edges; '
         'hướng đầu mũi tên và hướng luồng kết hợp được báo riêng.',
         'Nếu ảnh không có nhãn hướng, không được nói chương trình đúng hướng 100%.'),
        ('21. Điều kiện đúng hoàn toàn một ảnh',
         'Exact = (Nkhớp=Ndự_đoán=Nnhãn) ∧ (Nđúng_loại=Nkhớp) ∧ '
         '(Eđúng=Edự_đoán=Enhãn)',
         'Dấu ∧ nghĩa là đồng thời. Đây là cờ exact cho ký hiệu, loại và cạnh vô hướng.',
         'evaluate.py tính exact; direction_exact và flow_direction_exact là cờ riêng.',
         'Exact của đồ thị chưa bao gồm hướng mũi tên nếu không chấm thêm cờ hướng.'),
    ]),
    ('E. Biến thể trong phần thực nghiệm', [
        ('22. Thu nhỏ ảnh',
         'W′≈0,5W;  H′≈0,5H;  c′ₓ=(cₓ+0,5)sₓ−0,5;  c′ᵧ=(cᵧ+0,5)sᵧ−0,5',
         'sₓ,sᵧ là tỷ lệ kích thước thực tế sau resize; công thức tâm tính theo tâm pixel '
         'để nhãn vẫn khớp với ảnh thu nhỏ.',
         'benchmark.py tạo biến thể half_size bằng INTER_AREA rồi biến đổi tâm nhãn.',
         'Dùng để xem thuật toán có giữ được ký hiệu và cạnh ở độ phân giải thấp hay không.'),
        ('23. Nhiễu Gaussian',
         'I′(x,y)=clip(I(x,y)+η(x,y),0,255),  η∼N(0,20²)',
         'η là nhiễu độc lập có trung bình 0 và độ lệch chuẩn 20 mức xám.',
         'benchmark.py tạo noise_sigma20 với seed=41 để lần chạy có thể tái lập.',
         'Mô phỏng ảnh có nhiễu; đây là biến thể từ ảnh cũ, không phải ảnh thử độc lập.'),
        ('24. Xoay ảnh',
         'x′=cₓ+(x−cₓ)cosθ+(y−cᵧ)sinθ;  '
         'y′=cᵧ−(x−cₓ)sinθ+(y−cᵧ)cosθ',
         '(cₓ,cᵧ) là tâm xoay; θ là góc truyền cho OpenCV. '
         'Dấu trong công thức theo hệ tọa độ ảnh, nơi trục y hướng xuống.',
         'benchmark.py dùng getRotationMatrix2D/warpAffine cho 3° và 10°, '
         'và cv2.rotate cho 90°; tâm nhãn được nhân với chính ma trận OpenCV.',
         'Đánh giá sức chịu lệch góc chụp; khi trình bày số liệu nhớ nói các ảnh xoay '
         'được sinh từ ảnh phát triển.'),
    ]),
]


def paragraph(doc, text):
    p = doc.add_paragraph(text)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Cm(0.5)
    return p


def add_formulas(doc):
    doc.add_heading(MARKER, 1)
    paragraph(doc, 'Các biểu thức dưới đây mô tả đúng các phép xử lý đang có trong mã nguồn. '
              'Những thuật toán thư viện như Otsu, Gaussian và nắn phối cảnh được gọi qua '
              'OpenCV; chương trình không tự viết lại bộ giải toán học của thư viện. '
              'Tùy loại ảnh, chương trình chọn các nhánh khác nhau nên không phải ảnh nào '
              'cũng đi qua mọi công thức.')
    paragraph(doc, 'Chương trình không huấn luyện mô hình học sâu và không tính F1-score, '
              'vì vậy tài liệu không gán các công thức huấn luyện hay F1 cho kết quả của bài. '
              'Tadpole là mô hình cục bộ tùy chọn được gọi để đề xuất sơ đồ khi cần.')
    for title, formulas in GROUPS:
        doc.add_heading(title, 2)
        for name, formula, symbols, code, speech in formulas:
            doc.add_heading(name, 3)
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.7)
            run = p.add_run(formula)
            run.bold = True
            run.font.name = 'Cambria Math'
            run.font.size = Pt(12)
            paragraph(doc, 'Ký hiệu: ' + symbols)
            paragraph(doc, 'Trong chương trình: ' + code)
            paragraph(doc, 'Cách trình bày: ' + speech)
    doc.add_heading('F. Gợi ý trả lời khi bảo vệ', 2)
    for question, answer in [
        ('Bài nhận dạng bằng gì?', 'Tuyến chính dùng xử lý ảnh hình học OpenCV: '
         'tách nét, dò contour, phân loại hình và dựng đồ thị NetworkX. '
         'Mô hình Tadpole cục bộ chỉ là phương án tùy chọn khi kết quả hình học chưa đủ rõ.'),
        ('Công thức quan trọng nhất?', 'Nêu Otsu/ngưỡng thích nghi để tách nét; '
         'tỷ lệ lấp đầy và góc cạnh để nhận hình; khoảng cách pixel–hộp để tìm dây; '
         'đồ thị G=(V,E) để biểu diễn; precision/recall để đánh giá.'),
        ('Tại sao có ảnh báo đúng nhưng vẫn cần kiểm tra?', 'Chỉ số exact được tính '
         'trên nhãn đã có. Hướng có thể chưa được gán nhãn hoặc được suy từ cấu trúc. '
         'Ảnh dùng chỉnh thuật toán là kiểm tra hồi quy, chưa đo được độ đúng với mọi ảnh mới.'),
    ]:
        p = doc.add_paragraph()
        p.add_run(question + ' ').bold = True
        p.add_run(answer)
    doc.add_heading('G. Ví dụ tính nhanh khi thuyết trình', 2)
    for title, explanation in [
        ('Tỷ lệ lấp đầy', 'Một viền có diện tích 4.500 pixel² nằm trong hộp 100×100 pixel. '
         'Khi đó f=4.500/10.000=0,45. Đây là một dấu hiệu hình học; '
         'chương trình còn xét số góc và độ nghiêng trước khi kết luận loại hình.'),
        ('Precision và recall', 'Nhãn có 10 ký hiệu, máy tìm 9 ký hiệu và 8 ký hiệu ghép đúng tâm. '
         'Precision nút=8/9≈88,9%; recall nút=8/10=80%. Nếu 7 trong 8 nút khớp '
         'được gọi đúng loại, độ đúng loại=7/8=87,5%.'),
        ('Cặp nối và hướng', 'Nếu nhãn có 5 cặp nối, máy đưa ra 6 cặp và 4 cặp đúng, '
         'precision cạnh=4/6≈66,7%, recall cạnh=4/5=80%. '
         'Cặp nối đúng chưa chứng minh chiều mũi tên đúng; chiều được chấm riêng.'),
    ]:
        p = doc.add_paragraph()
        p.add_run(title + ': ').bold = True
        p.add_run(explanation)


def main():
    guide = Document()
    section = guide.sections[0]
    section.top_margin = section.bottom_margin = Cm(2)
    section.left_margin = section.right_margin = Cm(2.5)
    guide.styles['Normal'].font.name = 'Times New Roman'
    guide.styles['Normal'].font.size = Pt(11)
    guide.add_heading('GIẢI THÍCH CÔNG THỨC ĐỀ TÀI 41', 0)
    paragraph(guide, 'Tài liệu ôn tập thuyết trình và phụ lục để chèn vào báo cáo chính.')
    add_formulas(guide)
    guide.save(GUIDE)

    report = Document(REPORT)
    existing = next((p for p in report.paragraphs if p.text == MARKER), None)
    if existing is None:
        report.add_page_break()
    else:
        body = report.element.body
        children = list(body)
        for child in children[children.index(existing._p):]:
            if child.tag != qn('w:sectPr'):
                body.remove(child)
    add_formulas(report)
    report.save(REPORT)
    print(GUIDE)
    print(REPORT)


if __name__ == '__main__':
    main()
