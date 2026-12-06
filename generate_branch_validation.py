"""Tạo sơ đồ phân nhánh tổng hợp có nhãn hình học để kiểm tra nhận dạng."""
import argparse
import copy
import json
from pathlib import Path

import cv2
import numpy as np
from image_io import write_image


def branch_case(reverse=False, arrows=True):
    image=np.full((1000,900,3),255,np.uint8)
    ink=(0,0,0)
    def connector(start,end,tip_length):
        if arrows:
            cv2.arrowedLine(image,start,end,ink,4,tipLength=tip_length)
        else:
            cv2.line(image,start,end,ink,4)
    centers=[(450,100),(450,350),(200,800),(700,800)]
    nodes=[dict(id=i,shape='diamond' if i==1 else 'oval',center=list(center))
           for i,center in enumerate(centers)]
    for i in (0,2,3):
        cv2.ellipse(image,centers[i],(110,55),0,0,360,ink,4)
    polygon=np.array([[450,260],[600,350],[450,440],[300,350]],np.int32)
    cv2.polylines(image,[polygon],True,ink,4)
    if reverse:
        connector((450,250),(450,165),.22)
    else:
        connector((450,165),(450,250),.22)
    for x,side in ((200,300),(700,600)):
        if reverse:
            cv2.line(image,(x,735),(x,350),ink,4)
            tip=side-10 if x<450 else side+10
            connector((x,350),(tip,350),.22)
        else:
            cv2.line(image,(side,350),(x,350),ink,4)
            connector((x,350),(x,735),.06)
    edges=[[0,1],[1,2],[1,3]]
    truth=dict(nodes=nodes,edges=edges,
               directed_edges=[list(reversed(e)) for e in edges] if reverse else copy.deepcopy(edges))
    if not arrows:
        truth['directed_edges']=[]
    return image,truth


def generate(output):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=False)
    samples=[]
    for reverse in (False,True):
        original,truth=branch_case(reverse)
        for scale in (.6,.8,1.2):
            resized=cv2.resize(original,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
            for horizontal in (False,True):
                image=resized.copy()
                label=copy.deepcopy(truth)
                for node in label['nodes']:
                    node['center']=[(c+.5)*scale-.5 for c in node['center']]
                if horizontal:
                    height=image.shape[0]
                    image=cv2.rotate(image,cv2.ROTATE_90_CLOCKWISE)
                    for node in label['nodes']:
                        x,y=node['center']
                        node['center']=[height-1-y,x]
                name=f'branch_{scale}_{"reverse" if reverse else "forward"}_{"horizontal" if horizontal else "vertical"}.png'
                write_image(output/name,image)
                samples.append(dict(image=name,size=list(image.shape[1::-1]),labeled=True,**label))
    data=dict(description='Synthetic branching geometry with diamond nodes and elbow connectors. '
                          'Reverse cases test arrow recognition, not valid flowchart semantics. '
                          'Not real-world data; labels come from drawing geometry.',samples=samples)
    (output/'labels.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Đã tạo {len(samples)} ảnh và nhãn: {output}')
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('datasets/branch_validation'))
    generate(parser.parse_args().output)
