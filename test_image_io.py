import tempfile
import unittest
import json
import shutil
import subprocess
import struct
import cv2
from pathlib import Path
from unittest.mock import patch
import numpy as np
from generate_decision_sample import decision_image
from image_io import read_image,write_image
from main import run
from batch import process_folder
from prepare_photo_dataset import prepare_photo_dataset


class ImageIOTests(unittest.TestCase):
    def test_jpeg_exif_orientation_is_applied(self):
        image=np.full((40,80,3),255,np.uint8)
        image[5:20,5:20]=0
        ok,encoded=cv2.imencode('.jpg',image)
        self.assertTrue(ok)
        jpeg=encoded.tobytes()
        tiff=(b'II*\x00\x08\x00\x00\x00\x01\x00\x12\x01\x03\x00'
              b'\x01\x00\x00\x00\x06\x00\x00\x00\x00\x00\x00\x00')
        payload=b'Exif\x00\x00'+tiff
        marked=jpeg[:2]+b'\xff\xe1'+struct.pack('>H',len(payload)+2)+payload+jpeg[2:]
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'phone.jpg'
            path.write_bytes(marked)
            oriented=read_image(path)
            self.assertEqual(oriented.shape,(80,40,3))
            self.assertLess(oriented[5,25].mean(),30)

    @unittest.skipUnless(shutil.which('sips'),'HEIC cần sips trên macOS')
    def test_heic_photo_workflow(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            source=root/'phone'
            source.mkdir()
            png=root/'sample.png'
            write_image(png,decision_image())
            heic=source/'Sơ đồ.heic'
            subprocess.run(['sips','-s','format','heic',str(png),'--out',str(heic)],
                           capture_output=True,check=True,timeout=30)
            image=read_image(heic)
            self.assertEqual(image.shape,decision_image().shape)
            _,report=process_folder(source,root/'reports')
            self.assertEqual((report['succeeded'],report['failed']),(1,0))
            self.assertEqual((report['results'][0]['node_count'],report['results'][0]['edge_count']),(4,3))
            labels,manifest=prepare_photo_dataset(source,root/'normalized')
            self.assertEqual(len(manifest),1)
            self.assertFalse(json.loads(labels.read_text())['samples'][0]['labeled'])

    def test_transparent_diagram_unicode_path(self):
        image=decision_image()
        alpha=np.where(np.all(image==255,axis=2),0,255).astype(np.uint8)
        rgba=np.dstack((image,alpha))
        rgba[alpha==0,:3]=0
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'Sơ đồ điều kiện.png'
            write_image(path,rgba)
            np.testing.assert_array_equal(read_image(path),image)
            result=run(path,Path(temp)/'kết quả',quiet=True)
            self.assertEqual([n['shape'] for n in result['nodes']],['oval','diamond','oval','oval'])
            self.assertEqual({(e['from'],e['to']) for e in result['edges']},{(0,1),(1,2),(1,3)})

    def test_gray16_and_partial_alpha(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'image.png'
            write_image(path,np.array([[0,65535]],dtype=np.uint16))
            np.testing.assert_array_equal(read_image(path),[[[0,0,0],[255,255,255]]])
            write_image(path,np.array([[[0,0,0,128]]],dtype=np.uint8))
            np.testing.assert_array_equal(read_image(path),[[[127,127,127]]])

    def test_failure_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'empty.png'
            path.touch()
            with self.assertRaisesRegex(ValueError,'Ảnh rỗng'):
                read_image(path)
            with patch('image_io.cv2.imencode',return_value=(False,None)):
                with self.assertRaisesRegex(ValueError,'Không lưu được ảnh'):
                    write_image(path,np.zeros((2,2,3),np.uint8))
            with self.assertRaisesRegex(ValueError,'Không lưu được ảnh'):
                write_image(Path(temp)/'missing'/'output.png',np.zeros((2,2,3),np.uint8))

if __name__=='__main__':
    unittest.main()
