"""Tạo ảnh hai ký hiệu không có đường nối."""
from pathlib import Path
import cv2
import numpy as np


def disconnected_image():
    image = np.full((600, 900, 3), 255, np.uint8)
    for x in (230, 650):
        cv2.ellipse(image, (x, 270), (140, 65), 0, 0, 360, (0, 0, 0), 4)
    cv2.putText(image, 'A', (216, 280), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
    cv2.putText(image, 'B', (636, 280), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
    return image


if __name__ == '__main__':
    target = Path(__file__).parent / 'sample_disconnected.png'
    if target.exists():
        raise SystemExit(f'Ảnh đã tồn tại: {target}')
    if not cv2.imwrite(str(target), disconnected_image()):
        raise SystemExit('Không lưu được ảnh.')
    print(target)
