"""Apply explicit human-reviewed edge edits to a diagram hypothesis."""
import argparse
import json
from pathlib import Path

from image_io import read_image, write_image
from vlm_recognize import draw_symbol_preview


def review_graph(graph_path, edits_path, image_path, output_dir):
    graph_path,edits_path,image_path,output_dir=map(Path,
        (graph_path,edits_path,image_path,output_dir))
    graph=json.loads(graph_path.read_text(encoding='utf-8'))
    edits=json.loads(edits_path.read_text(encoding='utf-8'))
    ids={node['id'] for node in graph['nodes']}
    edges={(edge['from'],edge['to']) for edge in graph['edges']}
    if len(edges)!=len(graph['edges']):
        raise ValueError('Đồ thị đầu vào có cung trùng lặp.')
    for pair in edits.get('remove_edges',[]):
        pair=tuple(pair)
        if len(pair)!=2 or pair not in edges:
            raise ValueError(f'Cung cần xóa không có trong đồ thị: {pair}')
        edges.remove(pair)
    for pair in edits.get('add_edges',[]):
        pair=tuple(pair)
        if len(pair)!=2 or any(node not in ids for node in pair) or pair[0]==pair[1]:
            raise ValueError(f'Cung thêm không hợp lệ: {pair}')
        edges.add(pair)
    reviewed=dict(graph)
    reviewed['edges']=[{'from':a,'to':b,'label':'','detection':'manual_review'}
                       for a,b in sorted(edges)]
    reviewed['edge_count']=len(edges)
    reviewed['review']={'status':'manually_reviewed','source_graph':str(graph_path),
                        'edits':edits,'note':'Cung được đối chiếu thủ công trên ảnh; không phải kết quả tự động.'}
    output_dir.mkdir(parents=True,exist_ok=False)
    (output_dir/'graph.json').write_text(json.dumps(reviewed,ensure_ascii=False,indent=2),encoding='utf-8')
    write_image(output_dir/'preview.png',draw_symbol_preview(
        read_image(image_path),reviewed,'Manually reviewed graph; links are schematic.'))
    return reviewed


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Áp dụng sửa cung đã đối chiếu thủ công.')
    parser.add_argument('graph',type=Path)
    parser.add_argument('edits',type=Path)
    parser.add_argument('image',type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    result=review_graph(args.graph,args.edits,args.image,args.output)
    print(f"Đã lưu {result['node_count']} ký hiệu và {result['edge_count']} cung tại {args.output}")
