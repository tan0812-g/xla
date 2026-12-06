"""Đánh giá biến thể ảnh, giữ nhãn tâm theo phép biến đổi hình học."""
import argparse
import copy
import csv
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from evaluate import diagnose_directions, score, score_directions, validate_dataset
from main import preprocess
from recognition import detect_nodes, build_graph
from image_io import read_image
from report_html import write_experiment_report
from direction import orient_edges


def variants(image, truth):
    yield 'original', image, copy.deepcopy(truth)
    half=cv2.resize(image,None,fx=0.5,fy=0.5,interpolation=cv2.INTER_AREA)
    label=copy.deepcopy(truth)
    sx,sy=half.shape[1]/image.shape[1],half.shape[0]/image.shape[0]
    for node in label['nodes']:
        x,y=node['center']
        node['center']=[(x+0.5)*sx-0.5,(y+0.5)*sy-0.5]
    yield 'half_size',half,label
    yield 'blur_7px',cv2.GaussianBlur(image,(7,7),1.5),copy.deepcopy(truth)
    rng=np.random.default_rng(41)
    noisy=np.clip(image.astype(float)+rng.normal(0,20,image.shape),0,255).astype(np.uint8)
    yield 'noise_sigma20',noisy,copy.deepcopy(truth)
    h,w=image.shape[:2]
    for angle in [3,10]:
        matrix=cv2.getRotationMatrix2D((w/2,h/2),angle,1)
        rotated=cv2.warpAffine(image,matrix,(w,h),borderValue=(255,255,255))
        label=copy.deepcopy(truth)
        for node in label['nodes']:
            node['center']=(matrix@np.array([*node['center'],1])).tolist()
        yield f'rotate_{angle}deg',rotated,label
    quarter=cv2.rotate(image,cv2.ROTATE_90_CLOCKWISE)
    label=copy.deepcopy(truth)
    for node in label['nodes']:
        x,y=node['center']
        node['center']=[h-1-y,x]
    yield 'rotate_90deg',quarter,label


def benchmark(labels, output):
    data=json.loads(labels.read_text(encoding='utf-8'))
    validate_dataset(data)
    rows=[]
    diagnostics=[]
    for sample in data['samples']:
        image=read_image(labels.parent/sample['image'])
        if list(image.shape[1::-1])!=sample['size']:
            raise ValueError(f'Ảnh bị thiếu hoặc kích thước khác nhãn: {sample["image"]}')
        for variant,transformed,truth in variants(image,sample):
            start=perf_counter()
            binary=preprocess(transformed)
            nodes=detect_nodes(binary)
            graph=build_graph(nodes,binary)
            oriented=orient_edges(nodes,graph,binary) if 'directed_edges' in truth else []
            elapsed=round((perf_counter()-start)*1000,2)
            metrics=score(nodes,graph.edges(),truth,min(transformed.shape[:2])*0.02)
            direction_metrics=score_directions(nodes,oriented,truth,min(transformed.shape[:2])*0.02)
            for detail in diagnose_directions(nodes,oriented,truth,min(transformed.shape[:2])*0.02):
                diagnostics.append(dict(image=sample['image'],variant=variant,**detail))
            rows.append(dict(image=sample['image'],variant=variant,**metrics,**direction_metrics,processing_ms=elapsed))
    summary=[]
    for variant in dict.fromkeys(row['variant'] for row in rows):
        group=[r for r in rows if r['variant']==variant]
        labeled=[r for r in group if r['direction_labeled']]
        outcomes=[detail for detail in diagnostics if detail['variant']==variant]
        summary.append(dict(variant=variant,total=len(group),exact=sum(r['exact'] for r in group),
                            direction_labeled=len(labeled),
                            direction_exact=sum(r['direction_exact'] for r in labeled),
                            direction_correct=sum(r['correct_directions'] for r in labeled),
                            direction_expected=sum(r['expected_directions'] for r in labeled),
                            direction_wrong=sum(r['wrong_directions'] for r in labeled),
                            direction_unknown=sum(d['status']=='unknown' for d in outcomes),
                            direction_missing_graph_edge=sum(d['status']=='missing_graph_edge' for d in outcomes),
                            direction_unmatched_node=sum(d['status']=='unmatched_node' for d in outcomes),
                            direction_reversed=sum(d['status']=='reversed' for d in outcomes)))
    report=dict(note='Synthetic transformations of development images; not an independent real-world test. Exact measures localized nodes, types and undirected edges. Arrow direction is scored separately when labeled.',seed=41,summary=summary,samples=rows,direction_diagnostics=diagnostics)
    output.mkdir(parents=True,exist_ok=True)
    report['dataset_note']=data.get('description','')
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    with (output/'samples.csv').open('w',encoding='utf-8-sig',newline='') as file:
        if rows:
            writer=csv.DictWriter(file,fieldnames=list(rows[0]))
            writer.writeheader(); writer.writerows(rows)
    with (output/'direction_diagnostics.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=['image','variant','true_source','true_target',
                                                'predicted_source','predicted_target','status'])
        writer.writeheader()
        writer.writerows(diagnostics)
    write_experiment_report(report, output)
    for item in summary:
        print(f"{item['variant']}: {item['exact']}/{item['total']} đồ thị; {item['direction_correct']}/{item['direction_expected']} hướng đúng, {item['direction_wrong']} hướng sai")
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Thực nghiệm ảnh mờ, nhiễu, thu nhỏ và xoay.')
    parser.add_argument('--labels',type=Path,default=Path(__file__).with_name('sample_labels.json'))
    parser.add_argument('--output',type=Path,default=Path('results/robustness'))
    args=parser.parse_args()
    benchmark(args.labels,args.output)
