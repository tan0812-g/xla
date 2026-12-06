"""Recheck arcs in an existing boxed-symbol graph against a phone image."""
import argparse
import json
from pathlib import Path

from image_io import read_image, write_image
from recognize_auto import build_edge_proposal, inspect_long_model_edges
from vlm_recognize import draw_symbol_preview


def propose_arcs(image_path, graph_path, output_dir):
    image_path, graph_path, output_dir = map(Path, (image_path, graph_path, output_dir))
    graph=json.loads(graph_path.read_text(encoding='utf-8'))
    evidence=inspect_long_model_edges(image_path,graph)
    if evidence['status']=='not_checked':
        raise ValueError(evidence['reason'])
    proposal=build_edge_proposal(graph,evidence)
    output_dir.mkdir(parents=True,exist_ok=False)
    (output_dir/'evidence.json').write_text(
        json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    (output_dir/'graph.json').write_text(
        json.dumps(proposal,ensure_ascii=False,indent=2),encoding='utf-8')
    write_image(output_dir/'preview.png',draw_symbol_preview(
        read_image(image_path),proposal,
        'Automatic arc proposal; review arrows and junctions.'))
    return proposal


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Đề xuất cung từ nét mực trên ảnh giấy kẻ.')
    parser.add_argument('image',type=Path)
    parser.add_argument('symbol_graph',type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    result=propose_arcs(args.image,args.symbol_graph,args.output)
    print(f"Đề xuất {result['node_count']} ký hiệu, {result['edge_count']} cung: {args.output}")
