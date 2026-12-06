"""Tạo lại mẫu phân nhánh với các đầu mũi tên hướng xuống rõ ràng."""
from pathlib import Path
import cv2
import numpy as np
from image_io import write_image


def branch_image():
    image = np.full((1400, 1800, 3), 255, np.uint8)
    ink = (17, 17, 17)
    cv2.ellipse(image, (900,150), (240,90), 0, 0, 360, ink, 10)
    cv2.arrowedLine(image, (900,240), (900,380), ink, 10, tipLength=.2)
    cv2.line(image, (540,380), (1260,380), ink, 10)
    for x, label in ((540,'A'), (1260,'B')):
        cv2.arrowedLine(image, (x,380), (x,500), ink, 10, tipLength=.25)
        cv2.rectangle(image, (x-230,510), (x+230,690), ink, 10)
        cv2.arrowedLine(image, (x,690), (x,830), ink, 10, tipLength=.2)
        cv2.ellipse(image, (x,940), (240,100), 0, 0, 360, ink, 10)
        for text, y in [('NHANH '+label, 620), ('KET THUC '+label, 960)]:
            size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 1.2, 2)[0]
            cv2.putText(image, text, (x-size[0]//2,y), cv2.FONT_HERSHEY_SIMPLEX,1.2,ink,2,cv2.LINE_AA)
    cv2.putText(image, 'BAT DAU', (810,165), cv2.FONT_HERSHEY_SIMPLEX,1.2,ink,2,cv2.LINE_AA)
    return image


if __name__ == '__main__':
    target = Path(__file__).with_name('sample_branch.png')
    if target.exists():
        raise SystemExit(f'Ảnh đã tồn tại: {target}')
    write_image(target, branch_image())
