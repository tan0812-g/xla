"""Tạo ảnh chụp mô phỏng và nhãn hình học để kiểm tra chế độ --photo."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from image_io import read_image,write_image
from photo import prepare_photo
from evaluate import validate_dataset


def generate(output, labels_path=None):
    output=Path(output)
    root=Path(__file__).parent
    labels_path=Path(labels_path) if labels_path is not None else root/'datasets/activity_pdf/page06_labels.json'
    data=json.loads(labels_path.read_text(encoding='utf-8'))
    validate_dataset(data)
    if len(data['samples'])!=1:
        raise ValueError('Bộ tạo ảnh chụp cần đúng một ảnh đã gán nhãn.')
    truth=data['samples'][0]
    source=read_image(labels_path.parent/truth['image'])
    if list(source.shape[1::-1])!=truth['size']:
        raise ValueError('Kích thước ảnh nguồn không khớp nhãn.')
    output.mkdir(parents=True,exist_ok=False)
    h,w=source.shape[:2]
    src=np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]])
    variants=[
        ('dark',45,[[170,140],[1830,100],[1800,2480],[130,2510]],0,0),
        ('light',222,[[230,180],[1810,160],[1870,2440],[170,2500]],0,0),
        ('shadow',80,[[130,180],[1840,90],[1760,2490],[180,2440]],.36,0),
        ('blur_noise',90,[[200,110],[1800,180],[1840,2460],[150,2520]],.18,5),
    ]
    raw=output/'raw'
    prepared=output/'prepared'
    raw.mkdir();prepared.mkdir()
    rng=np.random.default_rng(41)
    samples=[];manifest=[]
    for name,bg,corners,shadow,blur in variants:
        dst=np.float32(corners)
        to_photo=cv2.getPerspectiveTransform(src,dst)
        canvas=np.full((2700,2100,3),bg,np.uint8)
        warped=cv2.warpPerspective(source,to_photo,(2100,2700))
        mask=cv2.warpPerspective(np.full((h,w),255,np.uint8),to_photo,(2100,2700))>0
        canvas[mask]=warped[mask]
        if shadow:
            x=np.linspace(1-shadow,1,2100,dtype=np.float32)
            canvas=np.clip(canvas.astype(np.float32)*x[None,:,None],0,255).astype(np.uint8)
        if blur:
            canvas=cv2.GaussianBlur(canvas,(blur,blur),1.1)
            canvas=np.clip(canvas.astype(np.float32)+rng.normal(0,6,canvas.shape),0,255).astype(np.uint8)
        filename=f'{name}.png'
        write_image(raw/filename,canvas)
        normalized,info=prepare_photo(canvas)
        write_image(prepared/filename,normalized)
        if not info['page_rectified']:
            raise ValueError(f'Không tìm được trang trong biến thể {name}')
        rect=np.float32(info['page_corners'])
        nw,nh=info['size']
        to_normalized=cv2.getPerspectiveTransform(rect,
            np.float32([[0,0],[nw-1,0],[nw-1,nh-1],[0,nh-1]]))
        labels=[]
        for node in truth['nodes']:
            point=np.float32([[node['center']]])
            photo_point=cv2.perspectiveTransform(point,to_photo)
            normalized_point=cv2.perspectiveTransform(photo_point,to_normalized)[0,0].tolist()
            labels.append(dict(id=node['id'],shape=node['shape'],center=normalized_point))
        samples.append(dict(image=filename,size=info['size'],labeled=True,nodes=labels,
                            edges=truth['edges'],directed_edges=truth['directed_edges']))
        manifest.append(dict(image=filename,**info))
    data=dict(description=f'Synthetic camera transformations of {truth["image"]}. Geometry labels are transformed from source labels; these are not real phone photos.',
              samples=samples)
    (prepared/'labels.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Đã tạo {len(samples)} biến thể: {output}')
    return prepared/'labels.json'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('datasets/photo_stress'))
    parser.add_argument('--labels',type=Path,help='File nhãn của đúng một ảnh nguồn; mặc định dùng trang 6')
    args=parser.parse_args()
    generate(args.output,args.labels)
