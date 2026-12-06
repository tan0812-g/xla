"""Đọc ảnh thống nhất: BGR 8-bit, alpha ghép trên nền trắng."""
from pathlib import Path
import subprocess
import tempfile
import cv2
import numpy as np


def read_image(path):
    path=Path(path)
    try:
        if path.suffix.lower() in {'.heic','.heif'}:
            with tempfile.TemporaryDirectory(prefix='xla_heic_') as folder:
                converted=Path(folder)/'converted.png'
                process=subprocess.run(['sips','-s','format','png',str(path),'--out',str(converted)],
                                       capture_output=True,text=True,timeout=60,check=False)
                if process.returncode!=0 or not converted.is_file():
                    raise ValueError(f'Không giải mã được ảnh HEIC/HEIF {path}: {process.stderr.strip()}')
                data=converted.read_bytes()
        else:
            data=path.read_bytes()
    except FileNotFoundError as exc:
        raise ValueError('Không có công cụ sips của macOS để đọc HEIC/HEIF.') from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f'Hết thời gian giải mã ảnh HEIC/HEIF: {path}') from exc
    except OSError as exc:
        raise ValueError(f'Không mở được ảnh {path}: {exc}') from exc
    if not data:
        raise ValueError(f'Ảnh rỗng: {path}')
    # IMREAD_UNCHANGED bỏ qua EXIF Orientation trong JPEG của điện thoại.
    # IMREAD_COLOR áp dụng chiều hiển thị; PNG/TIFF vẫn giữ kênh alpha và 16-bit.
    mode=cv2.IMREAD_COLOR if path.suffix.lower() in {'.jpg','.jpeg'} else cv2.IMREAD_UNCHANGED
    image=cv2.imdecode(np.frombuffer(data,dtype=np.uint8),mode)
    if image is None:
        raise ValueError(f'File không phải ảnh hợp lệ hoặc định dạng chưa hỗ trợ: {path}')
    if image.dtype == np.uint16:
        image=np.rint(image.astype(np.float64)/257).astype(np.uint8)
    elif image.dtype != np.uint8:
        raise ValueError(f'Chưa hỗ trợ kiểu pixel {image.dtype}: {path}')
    if image.ndim == 2:
        return cv2.cvtColor(image,cv2.COLOR_GRAY2BGR)
    if image.ndim != 3:
        raise ValueError(f'Số chiều ảnh không hỗ trợ: {path}')
    if image.shape[2] == 4:
        alpha=image[:,:,3:4].astype(np.float64)/255
        return np.rint(image[:,:,:3]*alpha+255*(1-alpha)).astype(np.uint8)
    if image.shape[2] == 3:
        return image
    raise ValueError(f'Số kênh ảnh không hỗ trợ: {path}')


def write_image(path,image):
    path=Path(path)
    try:
        ok,encoded=cv2.imencode(path.suffix,image)
        if not ok:
            raise ValueError('Bộ mã hóa không tạo được dữ liệu ảnh')
        path.write_bytes(encoded.tobytes())
    except (OSError,cv2.error,ValueError) as exc:
        raise ValueError(f'Không lưu được ảnh {path}: {exc}') from exc
