"""Tạo bản ảnh chụp đã nắn để gán nhãn và đánh giá theo đúng tọa độ."""
import argparse
import json
import tempfile
from pathlib import Path

from image_io import read_image,write_image
from photo import prepare_photo
from prepare_dataset import EXTENSIONS,prepare_dataset


def prepare_photo_dataset(source, destination):
    source,destination=Path(source),Path(destination)
    if not source.is_dir():
        raise ValueError(f'Không có thư mục ảnh: {source}')
    files=sorted(p for p in source.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONS)
    if not files:
        raise ValueError(f'Không tìm thấy ảnh trong {source}')
    if destination.exists():
        raise ValueError(f'Thư mục đích đã tồn tại: {destination}')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.xla_photo_',dir=destination.parent) as folder:
        staging=Path(folder)
        manifest=[]
        for index,path in enumerate(files,1):
            corrected,info=prepare_photo(read_image(path))
            name=f'{index:04d}_{path.stem}.png'
            write_image(staging/name,corrected)
            manifest.append(dict(source=str(path.resolve()),image=name,**info))
        (staging/'photo_sources.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
        prepare_dataset(staging)
        if destination.exists():
            raise ValueError(f'Thư mục đích đã tồn tại: {destination}')
        staging.rename(destination)
    labels=destination/'labels.json'
    print(f'Đã chuẩn hóa {len(files)} ảnh: {destination} | Nhãn chờ gán: {labels}')
    return labels,manifest


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    try:
        prepare_photo_dataset(args.source,args.destination)
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
