"""Tạo/ cập nhật mẫu nhãn cho ảnh kiểm tra do người dùng cung cấp."""
import argparse
import json
from pathlib import Path

from image_io import read_image


EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.bmp', '.tif', '.tiff', '.heic', '.heif'}


def prepare_dataset(folder: Path, labels: Path | None = None) -> tuple[Path, dict]:
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError(f'Không có thư mục ảnh: {folder}')
    labels = Path(labels) if labels is not None else folder / 'labels.json'
    if labels.parent.resolve() != folder.resolve():
        raise ValueError('File nhãn phải nằm cùng thư mục với ảnh.')
    existing = json.loads(labels.read_text(encoding='utf-8')) if labels.exists() else {
        'description': 'Independent images. Mark labeled=true only after filling all nodes and undirected edges.',
        'samples': [],
    }
    previous = {item['image']: item for item in existing['samples']}
    files = sorted(path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in EXTENSIONS)
    if not files:
        raise ValueError(f'Không tìm thấy ảnh trong {folder}')
    new = []
    for image_path in files:
        image = read_image(image_path)
        size = [image.shape[1], image.shape[0]]
        if image_path.name in previous:
            item = previous[image_path.name]
            if item['size'] != size:
                raise ValueError(f'Kích thước ảnh đã thay đổi sau khi gán nhãn: {image_path.name}')
            continue
        new.append({'image': image_path.name, 'size': size, 'labeled': False, 'nodes': [], 'edges': []})
    existing['samples'].extend(new)
    if new or not labels.exists():
        labels.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return labels, existing


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Tạo mẫu nhãn cho ảnh mới trong một thư mục.')
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    try:
        path, data = prepare_dataset(args.folder)
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    pending = sum(not item.get('labeled', True) for item in data['samples'])
    print(f'Nhãn: {path} | {len(data["samples"])} ảnh | {pending} ảnh chưa gán nhãn')
