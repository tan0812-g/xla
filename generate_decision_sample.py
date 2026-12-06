"""Tạo sơ đồ điều kiện bằng hình học; không thay thế ảnh đã tồn tại."""
from pathlib import Path
import cv2
import numpy as np


def decision_image():
    image = np.full((800,900,3),255,np.uint8)
    ink = (20,20,20)
    cv2.ellipse(image,(450,80),(115,45),0,0,360,ink,4)
    diamond = np.array([[450,210],[610,300],[450,390],[290,300]],np.int32)
    cv2.polylines(image,[diamond],True,ink,4)
    for x in [200,700]:
        cv2.ellipse(image,(x,650),(120,50),0,0,360,ink,4)
    cv2.arrowedLine(image,(450,125),(450,200),ink,4,tipLength=0.18)
    cv2.line(image,(290,300),(200,300),ink,4)
    cv2.arrowedLine(image,(200,300),(200,590),ink,4,tipLength=0.07)
    cv2.line(image,(610,300),(700,300),ink,4)
    cv2.arrowedLine(image,(700,300),(700,590),ink,4,tipLength=0.07)
    for text,point in [('START',(405,88)),('CHECK',(400,308)),('YES',(145,450)),('NO',(720,450)),('END A',(150,658)),('END B',(650,658))]:
        cv2.putText(image,text,point,cv2.FONT_HERSHEY_SIMPLEX,0.7,ink,2,cv2.LINE_AA)
    return image


if __name__ == '__main__':
    target=Path(__file__).parent/'sample_decision.png'
    if target.exists():
        raise SystemExit(f'Ảnh đã tồn tại: {target}')
    if not cv2.imwrite(str(target),decision_image()):
        raise SystemExit('Không lưu được ảnh.')
    print(target)
