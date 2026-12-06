"""Tạo bộ kiểm tra tổng hợp mới từ hình học, không lấy nhãn từ bộ nhận dạng."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from image_io import write_image


def generate(output, seed=2026):
    output = Path(output)
    # Không ghi đè dữ liệu đã gán nhãn hoặc kết quả của lượt trước.
    output.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(seed)
    samples = []
    for width, height in ((400,600), (600,900), (800,1200)):
        for direction in ('down', 'up', 'mixed', 'none'):
            for horizontal in (False, True):
                image = np.full((height,width,3),255,np.uint8)
                thickness = max(2, round(width*.006))
                cx = int(width*rng.uniform(.43,.57))
                ys = [round(height*f) for f in (.16,.5,.84)]
                rx, ry = round(width*rng.uniform(.16,.23)), round(height*.055)
                nodes = []
                for i, y in enumerate(ys):
                    shape = 'rectangle' if i==1 else 'oval'
                    if shape == 'rectangle':
                        cv2.rectangle(image,(cx-rx,y-ry),(cx+rx,y+ry),(0,0,0),thickness)
                    else:
                        cv2.ellipse(image,(cx,y),(rx,ry),0,0,360,(0,0,0),thickness)
                    nodes.append(dict(id=i,shape=shape,center=[cx,y]))
                oriented = []
                gap = max(3, thickness*2)
                for i in (0,1):
                    start, end = (cx,ys[i]+ry+gap), (cx,ys[i+1]-ry-gap)
                    reverse = direction=='up' or (direction=='mixed' and i==1)
                    if reverse:
                        start,end = end,start
                    if direction=='none':
                        cv2.line(image,start,end,(0,0,0),thickness)
                    else:
                        cv2.arrowedLine(image,start,end,(0,0,0),thickness,tipLength=.18)
                        oriented.append([i+1,i] if reverse else [i,i+1])
                if horizontal:
                    image=cv2.rotate(image,cv2.ROTATE_90_CLOCKWISE)
                    for node in nodes:
                        x,y=node['center']
                        node['center']=[height-1-y,x]
                name=f'{width}_{direction}_{"horizontal" if horizontal else "vertical"}.png'
                write_image(output/name,image)
                samples.append(dict(image=name,size=list(image.shape[1::-1]),labeled=True,
                                    nodes=nodes,edges=[[0,1],[1,2]],directed_edges=oriented))
    data=dict(description='Procedurally generated linear diagrams with geometry-derived labels. '
                          'New synthetic cases, not real photographs or a real-world accuracy estimate.',
              seed=seed,samples=samples)
    (output/'labels.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Đã tạo {len(samples)} ảnh và nhãn: {output}')
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('datasets/generated_validation'))
    parser.add_argument('--seed',type=int,default=2026)
    args=parser.parse_args()
    generate(args.output,args.seed)
