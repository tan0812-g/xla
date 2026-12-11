"""Giao diện desktop: python3 gui.py."""
from __future__ import annotations

import base64
from datetime import datetime
import json
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import uuid
import webbrowser

import cv2
from main import run
from batch import process_folder
from benchmark import benchmark
from evaluate import evaluate
from image_io import read_image
from recognize_auto import AUTO_STATUS_LABELS, recognize_auto


def auto_binary_image(output, decision):
    """Locate the selected binary mask, or a clearly labeled CV trial mask."""
    output = Path(output)
    if decision.get('backend') == 'geometric' and decision.get('result'):
        selected = (output / decision['result']).parent / 'binary.png'
        if selected.is_file():
            return selected, 'Ảnh nhị phân của phương án hình học đang hiển thị.'
    comparison = decision.get('comparison')
    if comparison:
        trials = (output / comparison).parent
        for mode in ('standard', 'adaptive_close', 'open_strokes'):
            candidate = trials / mode / 'binary.png'
            if candidate.is_file():
                return candidate, (
                    f'Ảnh nhị phân tham khảo từ chế độ {mode}. '
                    'Phương án đang hiển thị có thể dùng cách xử lý khác hoặc dùng ảnh gốc.'
                )
    return None, 'Chưa có ảnh nhị phân cho lượt nhận dạng này.'


class Application:
    def __init__(self, root):
        self.root = root
        self.path = None
        self.output = None
        self.images = {}
        self.messages = queue.Queue()
        self.busy = False
        self.batch_rows = {}
        self.batch_source = None
        root.title('Đề 41 — Nhận dạng sơ đồ dựa trên đồ thị')
        root.geometry('1200x800')
        toolbar = ttk.Frame(root, padding=12)
        toolbar.pack(fill='x')
        self.choose_button = ttk.Button(toolbar, text='Chọn ảnh', command=self.choose)
        self.choose_button.pack(side='left')
        self.sample_names = {'Tuyến tính': 'sodo.png', 'Phân nhánh': 'sample_branch.png', 'Điều kiện': 'sample_decision.png', 'Rời nhau': 'sample_disconnected.png'}
        self.sample_choice = tk.StringVar(value='Ảnh mẫu')
        self.sample_menu = ttk.Combobox(toolbar, textvariable=self.sample_choice,
                                         values=list(self.sample_names), state='readonly', width=16)
        self.sample_menu.pack(side='left', padx=(10, 0))
        self.sample_menu.bind('<<ComboboxSelected>>', self.choose_sample)
        self.run_button = ttk.Button(toolbar, text='Nhận dạng ảnh mới', command=self.start_auto, state='disabled')
        self.run_button.pack(side='left', padx=10)
        self.basic_button = ttk.Button(toolbar, text='Sơ đồ cơ bản', command=self.start, state='disabled')
        self.basic_button.pack(side='left')
        self.use_model = tk.BooleanVar(value=True)
        self.model_check = ttk.Checkbutton(toolbar, text='Dùng mô hình khi cần', variable=self.use_model)
        self.model_check.pack(side='left', padx=(10, 0))
        secondary_bar = ttk.Frame(root, padding=(12, 0, 12, 6))
        secondary_bar.pack(fill='x')
        self.folder_button = ttk.Button(secondary_bar, text='Thư mục cơ bản', command=self.choose_folder)
        self.folder_button.pack(side='left')
        self.benchmark_button = ttk.Button(secondary_bar, text='Thực nghiệm ảnh mẫu', command=self.start_benchmark)
        self.benchmark_button.pack(side='left', padx=10)
        self.evaluate_button = ttk.Button(secondary_bar, text='Đánh giá nhãn', command=self.choose_labels)
        self.evaluate_button.pack(side='left')
        self.report_button = ttk.Button(secondary_bar, text='Mở báo cáo',
                                        command=self.open_report, state='disabled',
                                        width=18)
        self.report_button.pack(side='left', padx=10)
        self.report_file = None
        self.filename = tk.StringVar(value='Chọn ảnh sơ đồ để bắt đầu.')
        ttk.Label(root, textvariable=self.filename, padding=10).pack(fill='x')
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill='both', expand=True, padx=12)
        self.views = {}
        self.empty_view_notes = {
            'proposal': 'Chọn ảnh rồi bấm “Nhận dạng ảnh mới” để xem kết quả đề xuất.',
            'detected': 'Chưa có ảnh ký hiệu. Hãy chạy nhận dạng trước.',
            'connections': 'Chưa có ảnh đường nối. Hãy chạy nhận dạng trước.',
            'graph': 'Chưa có ảnh đồ thị. Hãy chạy nhận dạng trước.',
            'binary': 'Chưa có ảnh nhị phân. Hãy chạy nhận dạng trước.',
        }
        for key, title in [('original','Ảnh gốc'), ('proposal','Kết quả ảnh mới'), ('detected','Ký hiệu'), ('connections','Đường nối'), ('graph','Đồ thị'), ('binary','Ảnh nhị phân')]:
            frame = ttk.Frame(self.tabs)
            self.tabs.add(frame, text=title)
            if key == 'binary':
                self.binary_note = tk.StringVar(value='Chạy nhận dạng để xem ảnh nhị phân.')
                ttk.Label(frame, textvariable=self.binary_note, padding=8,
                          wraplength=1000).pack(fill='x')
            label = ttk.Label(frame, anchor='center', text=self.empty_view_notes.get(key, ''),
                              wraplength=900, justify='center')
            label.pack(expand=True, fill='both')
            self.views[key] = label
        self.matrix_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.matrix_tab, text='Ma trận kề')
        ttk.Label(self.matrix_tab, text='1: có cạnh nối; 0: không có cạnh. Đồ thị hiện là vô hướng.', padding=10).pack(fill='x')
        self.matrix_note = tk.StringVar(value='Chưa có ma trận kề. Hãy chạy nhận dạng trước.')
        ttk.Label(self.matrix_tab, textvariable=self.matrix_note, padding=8).pack(fill='x')
        matrix_frame = ttk.Frame(self.matrix_tab)
        matrix_frame.pack(fill='both', expand=True)
        self.matrix = ttk.Treeview(matrix_frame, show='headings')
        matrix_y = ttk.Scrollbar(matrix_frame, orient='vertical', command=self.matrix.yview)
        matrix_x = ttk.Scrollbar(matrix_frame, orient='horizontal', command=self.matrix.xview)
        self.matrix.configure(yscrollcommand=matrix_y.set, xscrollcommand=matrix_x.set)
        matrix_y.pack(side='right', fill='y')
        matrix_x.pack(side='bottom', fill='x')
        self.matrix.pack(fill='both', expand=True)
        self.batch_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.batch_tab, text='Kết quả hàng loạt')
        ttk.Label(self.batch_tab, text='Nhấp đúp một ảnh để xem kết quả. “Đã xử lý” không có nghĩa là nhận dạng chính xác.', padding=10).pack(fill='x')
        columns = ('image','status','nodes','edges','type','processing_ms','total_ms','error')
        self.table = ttk.Treeview(self.batch_tab, columns=columns, show='headings')
        for column, title, width in zip(columns,
                                        ['Ảnh','Trạng thái','Nút','Cạnh','Loại sơ đồ','Thuật toán (ms)','Toàn bộ (ms)','Lỗi'],
                                        [220,100,50,50,180,125,125,300]):
            self.table.heading(column, text=title)
            self.table.column(column, width=width, stretch=False)
        scrollbar = ttk.Scrollbar(self.batch_tab, orient='vertical', command=self.table.yview)
        horizontal = ttk.Scrollbar(self.batch_tab, orient='horizontal', command=self.table.xview)
        self.table.configure(yscrollcommand=scrollbar.set, xscrollcommand=horizontal.set)
        scrollbar.pack(side='right', fill='y')
        horizontal.pack(side='bottom', fill='x')
        self.table.pack(fill='both', expand=True)
        self.table.bind('<Double-1>', self.open_batch_result)
        self.experiment_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.experiment_tab, text='Thực nghiệm')
        ttk.Label(self.experiment_tab, text='Biến thể của 4 ảnh dùng phát triển thuật toán; chưa phải tập ảnh thực tế độc lập.', padding=10).pack(fill='x')
        self.experiments = ttk.Treeview(self.experiment_tab, columns=('variant','correct','total'), show='headings')
        for key,title in [('variant','Tình huống'),('correct','Đồ thị đúng hoàn toàn'),('total','Tổng số ảnh')]:
            self.experiments.heading(key,text=title)
        self.experiments.pack(fill='both',expand=True)
        self.evaluation_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.evaluation_tab, text='Đánh giá nhãn')
        ttk.Label(self.evaluation_tab, text='So sánh ảnh với labels.json; ảnh chưa xác nhận nhãn sẽ bị từ chối.', padding=10).pack(fill='x')
        self.evaluation_table = ttk.Treeview(self.evaluation_tab,
            columns=('image','exact','nodes','types','edges','time'),show='headings')
        for key,title,width in [('image','Ảnh',240),('exact','Toàn bộ',85),('nodes','Nút ghép',100),
                                ('types','Loại đúng',100),('edges','Cạnh đúng',100),('time','ms',85)]:
            self.evaluation_table.heading(key,text=title)
            self.evaluation_table.column(key,width=width,stretch=True)
        self.evaluation_table.pack(fill='both',expand=True)
        self.summary = tk.StringVar(value='Hỗ trợ ảnh nét kín, nền sáng hoặc tối, sơ đồ bố cục ngang hoặc dọc.')
        ttk.Label(root, textvariable=self.summary, padding=12, wraplength=1000).pack(fill='x')
        ttk.Label(root, text='Đồ thị nền vô hướng. Hướng mũi tên dọc chỉ được ghi khi phát hiện đủ dấu hiệu.', padding=8).pack(fill='x')
        self.result_path = tk.StringVar()
        ttk.Entry(root, textvariable=self.result_path, state='readonly').pack(fill='x', padx=12, pady=8)
        root.after(100, self.poll)

    def show_image(self, key, path):
        image = read_image(path)
        h, w = image.shape[:2]
        ratio = min(1000/w, 480/h, 1)
        image = cv2.resize(image, (max(1, round(w*ratio)), max(1, round(h*ratio))))
        ok, png = cv2.imencode('.png', image)
        if not ok:
            raise ValueError('Không tạo được ảnh xem trước.')
        self.images[key] = tk.PhotoImage(data=base64.b64encode(png.tobytes()).decode('ascii'))
        self.views[key].configure(image=self.images[key], text='')

    def clear_view(self, key, note=None):
        self.views[key].configure(image='', text=note or self.empty_view_notes[key])
        self.images.pop(key, None)

    def choose(self):
        selected = filedialog.askopenfilename(title='Chọn ảnh sơ đồ', filetypes=[('Ảnh','*.png *.jpg *.jpeg *.webp *.heic *.heif *.bmp *.tif *.tiff'), ('Tất cả','*')])
        if not selected:
            return
        self.load_image(Path(selected))

    def choose_sample(self, event=None):
        name = self.sample_names.get(self.sample_choice.get())
        if name:
            self.load_image(Path(__file__).parent / name)

    def load_image(self, selected):
        if self.busy:
            return
        try:
            self.show_image('original', selected)
        except Exception as exc:
            messagebox.showerror('Không đọc được ảnh', str(exc))
            return
        self.path = Path(selected)
        self.filename.set(str(self.path))
        for key in ('proposal','detected','connections','graph','binary'):
            self.clear_view(key)
        self.binary_note.set('Chạy nhận dạng để xem ảnh nhị phân.')
        self.clear_matrix()
        self.result_path.set('')
        self.report_file = None
        self.report_button.configure(state='disabled')
        self.summary.set('Ảnh đã sẵn sàng. Bấm Nhận dạng ảnh mới để thử các cách xử lý và xem kết quả đề xuất.')
        self.tabs.select(0)
        self.run_button.configure(state='normal')

    def start(self):
        if self.path is None:
            return
        self.set_busy(True)
        self.summary.set('Đang phân tích ảnh…')
        # Mỗi lần chạy có thư mục riêng, không đè kết quả cũ.
        name = f'{self.path.stem}_{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}'
        output = Path(__file__).parent/'results'/'gui'/name
        threading.Thread(target=self.worker, args=(self.path, output), daemon=True).start()

    def start_auto(self):
        if self.path is None or self.busy:
            return
        self.set_busy(True)
        self.summary.set('Đang thử các cách nhận dạng ảnh mới…')
        name = f'{self.path.stem}_{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}'
        output = Path(__file__).parent/'results'/'gui_auto'/name
        threading.Thread(target=self.auto_worker,
                         args=(self.path, output, self.use_model.get()), daemon=True).start()

    def auto_worker(self, path, output, use_model):
        try:
            folder, decision = recognize_auto(path, output, use_model=use_model)
            self.messages.put((True, folder, {'auto_decision': decision}))
        except Exception as exc:
            self.messages.put((False, output, str(exc)))

    def set_busy(self, busy):
        self.busy = busy
        self.choose_button.configure(state='disabled' if busy else 'normal')
        self.sample_menu.configure(state='disabled' if busy else 'readonly')
        self.folder_button.configure(state='disabled' if busy else 'normal')
        self.benchmark_button.configure(state='disabled' if busy else 'normal')
        self.evaluate_button.configure(state='disabled' if busy else 'normal')
        self.run_button.configure(state='disabled' if busy or self.path is None else 'normal')
        self.basic_button.configure(state='disabled' if busy or self.path is None else 'normal')
        self.model_check.configure(state='disabled' if busy else 'normal')
        self.report_button.configure(state='disabled' if busy or self.report_file is None else 'normal')

    def open_report(self):
        if self.report_file is None or not self.report_file.is_file():
            messagebox.showerror('Chưa có báo cáo', 'Hãy nhận dạng một ảnh trước.')
            return
        webbrowser.open(self.report_file.resolve().as_uri())

    def choose_folder(self):
        selected = filedialog.askdirectory(title='Chọn thư mục chứa ảnh (không quét thư mục con)')
        if not selected:
            return
        self.set_busy(True)
        self.summary.set('Đang xử lý thư mục. Giao diện sẽ cập nhật khi hoàn tất…')
        threading.Thread(target=self.batch_worker, args=(Path(selected),), daemon=True).start()

    def batch_worker(self, source):
        try:
            output, report = process_folder(source, Path(__file__).parent/'results'/'batch')
            self.messages.put((True, output, report))
        except Exception as exc:
            self.messages.put((False, None, str(exc)))

    def start_benchmark(self):
        if self.busy:
            return
        self.set_busy(True)
        self.summary.set('Đang thực nghiệm ảnh gốc, thu nhỏ, mờ, nhiễu và xoay…')
        threading.Thread(target=self.benchmark_worker, daemon=True).start()

    def benchmark_worker(self):
        base = Path(__file__).parent
        output = base/'results'/'experiments'/uuid.uuid4().hex
        try:
            report = benchmark(base/'sample_labels.json', output)
            self.messages.put((True, output, {'experiment': report}))
        except Exception as exc:
            self.messages.put((False, output, str(exc)))

    def choose_labels(self):
        selected = filedialog.askopenfilename(title='Chọn labels.json đã gán nhãn',
                                              filetypes=[('File JSON','*.json')])
        if not selected:
            return
        self.set_busy(True)
        self.summary.set('Đang so sánh ảnh với nhãn chuẩn…')
        threading.Thread(target=self.evaluation_worker,args=(Path(selected),),daemon=True).start()

    def evaluation_worker(self, labels):
        output = Path(__file__).parent/'results'/'evaluation_runs'/uuid.uuid4().hex
        try:
            report = evaluate(labels,output)
            self.messages.put((True,output,{'evaluation':report}))
        except Exception as exc:
            self.messages.put((False,output,str(exc)))

    def display_evaluation(self, output, report):
        for item in self.evaluation_table.get_children():
            self.evaluation_table.delete(item)
        for row in report['samples']:
            self.evaluation_table.insert('','end',values=(row['image'], 'Đúng' if row['exact'] else 'Sai',
                f"{row['matched_nodes']}/{row['expected_nodes']}",
                f"{row['correct_types']}/{row['matched_nodes']}",
                f"{row['correct_edges']}/{row['expected_edges']}",row['processing_ms']))
        s=report['summary']
        self.summary.set(f"Đánh giá: {s['exact_graphs']}/{s['images']} ảnh khớp hoàn toàn. Xem báo cáo để đọc precision/recall.")
        self.result_path.set(str(output))
        self.report_file=output/'index.html'
        self.report_button.configure(state='normal' if self.report_file.is_file() else 'disabled')
        self.tabs.select(self.evaluation_tab)

    def display_experiment(self, output, report):
        names = {'original':'Ảnh gốc','half_size':'Thu nhỏ 50%','blur_7px':'Làm mờ','noise_sigma20':'Nhiễu Gaussian σ=20','rotate_3deg':'Xoay 3°','rotate_10deg':'Xoay 10°','rotate_90deg':'Xoay 90°'}
        for item in self.experiments.get_children():
            self.experiments.delete(item)
        for item in report['summary']:
            self.experiments.insert('', 'end', values=(names.get(item['variant'],item['variant']),item['exact'],item['total']))
        correct = sum(item['exact'] for item in report['summary'])
        total = sum(item['total'] for item in report['summary'])
        self.summary.set(f'Thực nghiệm: {correct}/{total} đồ thị khớp nhãn. Đúng hoàn toàn yêu cầu đúng vị trí, loại nút và từng cạnh.')
        self.result_path.set(str(output))
        self.report_file = output/'index.html'
        self.report_button.configure(state='normal' if self.report_file.is_file() else 'disabled')
        self.tabs.select(self.experiment_tab)

    def display_batch(self, output, report):
        self.report_file = output/'index.html' if (output/'index.html').is_file() else None
        self.report_button.configure(state='normal' if self.report_file is not None else 'disabled')
        for item in self.table.get_children():
            self.table.delete(item)
        self.batch_rows = {}
        self.batch_source = Path(report['source'])
        for row in report['results']:
            item = self.table.insert('', 'end', values=(row['image'], 'Đã xử lý' if row['status']=='ok' else 'Lỗi',
                row['node_count'], row['edge_count'], row['diagram_type'], row.get('processing_ms',''),
                row.get('total_ms',''), row['error']))
            self.batch_rows[item] = row
        self.summary.set(f"Hoàn tất {report['total']} ảnh: {report['succeeded']} đã xử lý, {report['failed']} lỗi. Bảng CSV: {output/'summary.csv'}")
        self.result_path.set(str(output))
        self.tabs.select(self.batch_tab)

    def open_batch_result(self, event=None):
        if self.busy:
            return
        selected = self.table.selection()
        if not selected:
            return
        row = self.batch_rows[selected[0]]
        if row['status'] != 'ok':
            messagebox.showerror('Ảnh xử lý lỗi', row['error'])
            return
        try:
            path = self.batch_source/row['image']
            output = Path(row['output'])
            result = json.loads((output/'result.json').read_text(encoding='utf-8'))
            self.show_image('original', path)
            self.display_single(output, result)
            self.path = path
            self.filename.set(str(path))
            self.set_busy(False)
        except Exception as exc:
            messagebox.showerror('Không mở được kết quả', str(exc))

    def display_single(self, output, result):
        self.clear_view('proposal', 'Lượt này chạy “Sơ đồ cơ bản”. Kết quả nằm ở các tab Ký hiệu, Đường nối và Đồ thị.')
        for key in ('detected','connections','graph','binary'):
            self.show_image(key, output/f'{key}.png')
        self.binary_note.set('Ảnh nhị phân của kết quả cơ bản đang hiển thị.')
        s = result['summary']
        self.show_matrix(result)
        names = {'linear':'Tuyến tính', 'branching_layout':'Phân nhánh theo bố cục', 'decision_layout':'Điều kiện (hình thoi)', 'branching_top_down':'Phân nhánh theo bố cục', 'decision_top_down':'Điều kiện (hình thoi)', 'empty':'Không tìm thấy ký hiệu', 'disconnected':'Các thành phần rời nhau', 'single_symbol':'Một ký hiệu', 'tree':'Cấu trúc cây', 'undirected_cycle':'Có chu trình vô hướng'}
        message = f"{names.get(s['diagram_type'],s['diagram_type'])} | {s['node_count']} nút | {s['edge_count']} cạnh | Liên thông: {'Có' if s['connected'] else 'Không'}"
        if 'processing_ms' in result:
            message += f" | Xử lý: {result['processing_ms']:.2f} ms"
        if s.get('warnings'):
            message += ' | Cần kiểm tra: ' + ' '.join(s['warnings'])
        self.summary.set(message)
        self.result_path.set(str(output))
        self.report_file = output/'report.html'
        self.report_button.configure(state='normal' if self.report_file.is_file() else 'disabled')
        self.tabs.select(self.views['graph'].master)

    def display_auto(self, output, decision):
        backend = decision.get('backend')
        for key in ('detected','connections','graph','binary'):
            note = ('Phương án nhận dạng này không tạo ảnh riêng cho tab này. '
                    'Xem “Kết quả ảnh mới” và “Mở báo cáo” để kiểm tra kết quả.')
            self.clear_view(key, note)
        self.clear_matrix()
        self.matrix_note.set('Phương án nhận dạng này chưa có ma trận kề trong giao diện. Xem báo cáo để kiểm tra các cạnh.')
        if backend == 'geometric' and decision.get('result'):
            result_folder = (output / decision['result']).parent
            for key in ('detected', 'connections', 'graph'):
                path = result_folder / f'{key}.png'
                if path.is_file():
                    self.show_image(key, path)
            result_file = output / decision['result']
            if result_file.is_file():
                self.show_matrix(json.loads(result_file.read_text(encoding='utf-8')))
        binary_path, binary_note = auto_binary_image(output, decision)
        self.binary_note.set(binary_note)
        if binary_path is not None:
            self.show_image('binary', binary_path)
        else:
            self.clear_view('binary', binary_note)
        preview = decision.get('preview')
        if preview:
            self.show_image('proposal', output/preview)
            self.tabs.select(self.views['proposal'].master)
        else:
            self.clear_view('proposal', 'Lượt nhận dạng này chưa tạo được ảnh kết quả. Xem “Mở báo cáo” để biết lý do.')
            self.tabs.select(self.views['original'].master)
        status = AUTO_STATUS_LABELS.get(decision.get('status'), 'Chưa rõ')
        backend = {'geometric':'Hình học', 'local_model':'Mô hình cục bộ',
                   'blue_ink_geometry':'Nét mực màu'}.get(
                       decision.get('backend'), 'Chưa chọn phương án')
        counts = (f"{decision.get('node_count')} ký hiệu, {decision.get('edge_count')} cạnh/cung"
                  if decision.get('node_count') is not None else 'Chưa có đồ thị đề xuất')
        if decision.get('return_wire_count') and decision.get('backend') == 'geometric':
            pairs = decision['edge_count']
            arcs = pairs + decision['return_wire_count']
            counts = f"{decision['node_count']} ký hiệu, {pairs} cặp nối, {arcs} đường nối"
        self.summary.set(f'{status} | {backend} | {counts}. {decision.get("note") or decision.get("reason") or ""}')
        self.result_path.set(str(output))
        self.report_file = output/'index.html'
        self.report_button.configure(state='normal' if self.report_file.is_file() else 'disabled')

    def clear_matrix(self):
        for item in self.matrix.get_children():
            self.matrix.delete(item)
        self.matrix.configure(columns=())
        self.matrix_note.set('Chưa có ma trận kề. Hãy chạy nhận dạng trước.')

    def show_matrix(self, result):
        self.clear_matrix()
        self.matrix_note.set('Ma trận kề của đồ thị đang hiển thị.')
        ids = sorted(int(node['id']) for node in result['nodes'])
        columns = ('id', *(f'n{node_id}' for node_id in ids))
        self.matrix.configure(columns=columns)
        self.matrix.heading('id', text='Nút')
        self.matrix.column('id', width=120, stretch=False, anchor='center')
        for node_id in ids:
            key = f'n{node_id}'
            self.matrix.heading(key, text=str(node_id))
            self.matrix.column(key, width=72, stretch=False, anchor='center')
        neighbors = {node_id: set() for node_id in ids}
        if 'adjacency' in result:
            neighbors.update({int(key): set(values) for key, values in result['adjacency'].items()})
        else:
            for edge in result['edges']:
                a, b = int(edge['from']), int(edge['to'])
                neighbors[a].add(b)
                neighbors[b].add(a)
        for node in sorted(result['nodes'], key=lambda item: int(item['id'])):
            node_id = int(node['id'])
            cells = [f"{node_id}: {node['shape']}", *(int(other in neighbors.get(node_id, set())) for other in ids)]
            self.matrix.insert('', 'end', values=cells)

    def worker(self, path, output):
        try:
            run(path, output)
            result = json.loads((output/'result.json').read_text(encoding='utf-8'))
            self.messages.put((True, output, result))
        except Exception as exc:
            self.messages.put((False, output, str(exc)))

    def poll(self):
        try:
            success, output, result = self.messages.get_nowait()
        except queue.Empty:
            pass
        else:
            self.set_busy(False)
            if success:
                try:
                    if 'auto_decision' in result:
                        self.display_auto(output, result['auto_decision'])
                    elif 'evaluation' in result:
                        self.display_evaluation(output, result['evaluation'])
                    elif 'experiment' in result:
                        self.display_experiment(output, result['experiment'])
                    elif 'results' in result:
                        self.display_batch(output, result)
                    else:
                        self.display_single(output, result)
                except Exception as exc:
                    self.summary.set(f'Đã xử lý nhưng không hiển thị được kết quả: {exc}')
            else:
                self.summary.set('Xử lý thất bại. Bạn có thể chọn ảnh khác hoặc thử lại.')
                messagebox.showerror('Lỗi xử lý', result)
        self.root.after(100, self.poll)


if __name__ == '__main__':
    root = tk.Tk()
    Application(root)
    root.mainloop()
