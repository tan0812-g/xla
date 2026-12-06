"""Chạy: python3 batch.py THU_MUC_ANH --output results/batch."""
import argparse
import csv
import json
from pathlib import Path
from time import perf_counter
import uuid

from main import run
from report_html import write_batch_report
from prepare_dataset import EXTENSIONS


def process_folder(source: Path, destination: Path, *, uml: bool = False, photo: bool = False,
                   er: bool = False, graph_mode: bool = False, adaptive: bool = False,
                   close_gaps: bool = False, infer_topology: bool = False,
                   open_strokes: bool = False, remove_rules: bool = False,
                   hybrid_strokes: bool = False, auto_preprocess: bool = False,
                   er_basic_structure: bool = False, blue_ink: bool = False,
                   blue_ink_saturation: int = 14):
    if sum((uml, er, graph_mode)) > 1:
        raise ValueError('Chỉ chọn một chế độ ký hiệu: --uml, --er hoặc --graph.')
    if infer_topology and not uml:
        raise ValueError('--infer-topology chỉ dùng cùng --uml.')
    if open_strokes and not uml:
        raise ValueError('--open-strokes chỉ dùng cùng --uml.')
    if hybrid_strokes and not uml:
        raise ValueError('--hybrid-strokes chỉ dùng cùng --uml.')
    if hybrid_strokes and open_strokes:
        raise ValueError('--hybrid-strokes và --open-strokes là hai chế độ loại trừ nhau.')
    if remove_rules and not photo:
        raise ValueError('--remove-rules chỉ dùng cùng --photo.')
    if blue_ink and not photo:
        raise ValueError('--blue-ink chỉ dùng cùng --photo.')
    if blue_ink_saturation != 14 and not blue_ink:
        raise ValueError('--blue-ink-saturation cần dùng cùng --blue-ink.')
    if er_basic_structure and not er:
        raise ValueError('--er-basic-structure chỉ dùng cùng --er.')
    if auto_preprocess and (not uml or adaptive or close_gaps or open_strokes):
        raise ValueError('--auto-preprocess chỉ dùng với --uml, không dùng cùng --adaptive, --close-gaps hoặc --open-strokes.')
    if not source.is_dir():
        raise ValueError(f'Không có thư mục: {source}')
    # Chỉ ảnh ngay trong thư mục, tránh đọc lại các ảnh kết quả bên dưới.
    files=sorted(p for p in source.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONS)
    if not files:
        raise ValueError(f'Không tìm thấy ảnh trong {source}')
    output=destination/uuid.uuid4().hex
    output.mkdir(parents=True,exist_ok=False)
    rows=[]
    for index,path in enumerate(files,1):
        target=output/f'{index:04d}_{path.stem}'
        row=dict(image=path.name,status='',page_rectified='',focus_score='',possibly_blurred='',node_count='',edge_count='',diagram_type='',preprocessing_mode='',processing_ms='',total_ms='',output=str(target.resolve()),error='')
        start=perf_counter()
        try:
            result=run(path,target,quiet=True,uml=uml,photo=photo,er=er,
                       graph_mode=graph_mode,adaptive=adaptive,close_gaps=close_gaps,
                       infer_topology=infer_topology,open_strokes=open_strokes,
                       remove_rules=remove_rules,hybrid_strokes=hybrid_strokes,
                       auto_preprocess=auto_preprocess,
                       er_basic_structure=er_basic_structure,blue_ink=blue_ink,
                       blue_ink_saturation=blue_ink_saturation)
            row.update(status='ok',**{key:result['summary'][key] for key in ['node_count','edge_count','diagram_type']})
            row['processing_ms']=result['processing_ms']
            row['preprocessing_mode']=result['auto_preprocessing']['selected']
            if photo:
                row['page_rectified']=result['photo_preprocessing']['page_rectified']
                row['focus_score']=result['photo_preprocessing']['focus_score']
                row['possibly_blurred']=result['photo_preprocessing']['possibly_blurred']
        except Exception as exc:
            row.update(status='error',error=str(exc))
        row['total_ms']=round((perf_counter()-start)*1000,2)
        rows.append(row)
        print(f'[{index}/{len(files)}] {path.name}: {row["status"]}')
    with (output/'summary.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report=dict(source=str(source.resolve()),uml=uml,photo=photo,er=er,graph=graph_mode,
                adaptive=adaptive,close_gaps=close_gaps,infer_topology=infer_topology,
                open_strokes=open_strokes,remove_rules=remove_rules,
                hybrid_strokes=hybrid_strokes,auto_preprocess=auto_preprocess,
                er_basic_structure=er_basic_structure,blue_ink=blue_ink,
                blue_ink_saturation=blue_ink_saturation if blue_ink else None,
                recognition_mode='graph' if graph_mode else 'er' if er else 'uml' if uml else 'simple',
                total=len(rows),succeeded=sum(r['status']=='ok' for r in rows),
                pages_not_rectified=sum(r['page_rectified'] is False for r in rows),
                possibly_blurred=sum(r['possibly_blurred'] is True for r in rows),
                failed=sum(r['status']=='error' for r in rows),
                note='ok means processing completed, not that recognition matches ground truth. Use evaluate.py for accuracy.',results=rows)
    (output/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    write_batch_report(report,output)
    print(f'Kết quả: {output.resolve()}')
    return output,report


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description='Nhận dạng tất cả ảnh ngay trong một thư mục.')
    parser.add_argument('folder',type=Path)
    parser.add_argument('--output',type=Path,default=Path('results/batch'))
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--uml',action='store_true',help='Nhận ký hiệu UML')
    mode.add_argument('--er',action='store_true',help='Nhận ký hiệu ER')
    parser.add_argument('--er-basic-structure',action='store_true',
                        help='Lọc cạnh oval–oval và oval–hình thoi của sơ đồ ER cơ bản')
    mode.add_argument('--graph',action='store_true',help='Nhận đồ thị các đỉnh oval')
    parser.add_argument('--photo',action='store_true',help='Nắn trang và cân bằng sáng ảnh chụp')
    parser.add_argument('--remove-rules',action='store_true',help='Thử giảm dòng kẻ ngang trên ảnh giấy có dòng')
    parser.add_argument('--blue-ink',action='store_true',help='Tách nét bút xanh/tím khỏi giấy ô ly nhạt')
    parser.add_argument('--blue-ink-saturation',type=int,default=14,
                        help='Ngưỡng bão hòa bút xanh (8–80); tăng khi lưới ô ly còn đậm')
    parser.add_argument('--adaptive',action='store_true',help='Dùng ngưỡng thích nghi cho nét mảnh')
    parser.add_argument('--auto-preprocess',action='store_true',help='Thử ngưỡng thích nghi và nối khe hở khi đồ thị UML ban đầu quá rời rạc')
    parser.add_argument('--close-gaps',action='store_true',help='Nối khe hở nhỏ trên viền ký hiệu')
    parser.add_argument('--open-strokes',action='store_true',help='Thử dò ký hiệu nét hở bằng mẫu hình học')
    parser.add_argument('--hybrid-strokes',action='store_true',help='Thử bổ sung khung chữ nhật nét hở vào kết quả UML')
    parser.add_argument('--infer-topology',action='store_true',help='Thử suy luận hướng UML từ cấu trúc đồ thị')
    args=parser.parse_args()
    try:
        _,report=process_folder(args.folder,args.output,uml=args.uml,photo=args.photo,
                                er=args.er,graph_mode=args.graph,adaptive=args.adaptive,
                                close_gaps=args.close_gaps,infer_topology=args.infer_topology,
                                open_strokes=args.open_strokes,remove_rules=args.remove_rules,
                                hybrid_strokes=args.hybrid_strokes,
                                auto_preprocess=args.auto_preprocess,
                                er_basic_structure=args.er_basic_structure,
                                blue_ink=args.blue_ink,
                                blue_ink_saturation=args.blue_ink_saturation)
    except ValueError as exc:
        parser.error(str(exc))
    raise SystemExit(1 if report['failed'] else 0)
