import json
import tempfile
import unittest
from pathlib import Path
import shutil
import cv2
import numpy as np

from batch import process_folder
from prepare_photo_dataset import prepare_photo_dataset


class PhotoWorkflowTests(unittest.TestCase):
    def test_blurred_photo_is_flagged_in_batch_and_image_report(self):
        source_image=Path(__file__).parent/'datasets/photo_stress/raw/blur_noise.png'
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'input';source.mkdir()
            shutil.copyfile(source_image,source/'blur.png')
            output,report=process_folder(source,root/'reports',photo=True,uml=True)
            self.assertEqual(report['possibly_blurred'],1)
            row=report['results'][0]
            self.assertIs(row['possibly_blurred'],True)
            self.assertLess(row['focus_score'],800)
            self.assertIn('Có thể mờ',(output/'index.html').read_text())
            result=json.loads((Path(row['output'])/'result.json').read_text())
            self.assertTrue(any('có thể bị mờ' in warning for warning in result['summary']['warnings']))

    def test_invalid_photo_leaves_no_partial_dataset(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'input'
            source.mkdir()
            cv2.imwrite(str(source/'a_valid.png'),np.full((200,300,3),245,np.uint8))
            (source/'z_broken.png').write_bytes(b'not an image')
            destination=root/'prepared'
            with self.assertRaisesRegex(ValueError,'không phải ảnh hợp lệ'):
                prepare_photo_dataset(source,destination)
            self.assertFalse(destination.exists())
            self.assertEqual(list(root.glob('.xla_photo_*')),[])
            (source/'z_broken.png').unlink()
            labels,manifest=prepare_photo_dataset(source,destination)
            self.assertTrue(labels.is_file())
            self.assertEqual(len(manifest),1)

    def test_batch_reports_photo_without_visible_page(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'input'
            source.mkdir()
            cv2.imwrite(str(source/'blank.png'),np.full((500,700,3),235,np.uint8))
            output,report=process_folder(source,root/'reports',photo=True)
            self.assertEqual(report['pages_not_rectified'],1)
            self.assertIs(report['results'][0]['page_rectified'],False)
            child=json.loads((Path(report['results'][0]['output'])/'result.json').read_text())
            self.assertTrue(any('chưa được nắn phối cảnh' in item for item in child['summary']['warnings']))
            self.assertIn('Chưa nắn',(output/'index.html').read_text())

    def test_batch_and_annotation_use_prepared_coordinates(self):
        source_image=Path(__file__).parent/'datasets/activity_pdf/page_06_photo_simulated.png'
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'input'
            source.mkdir()
            shutil.copyfile(source_image,source/'phone.png')
            output,report=process_folder(source,root/'reports',uml=True,photo=True)
            self.assertEqual((report['succeeded'],report['failed']),(1,0))
            result=json.loads((Path(report['results'][0]['output'])/'result.json').read_text())
            self.assertEqual((len(result['nodes']),len(result['edges'])),(10,9))
            self.assertTrue(result['photo_preprocessing']['page_rectified'])
            self.assertEqual(len(result['photo_preprocessing']['page_corners']),4)
            self.assertIn(result['photo_preprocessing']['boundary_method'],('brightness','edges'))
            child=Path(report['results'][0]['output'])
            self.assertTrue((child/'raw_input.png').is_file())
            self.assertTrue((child/'page_selection.png').is_file())
            self.assertIn('Góc giấy được chọn',(child/'report.html').read_text())
            labels,manifest=prepare_photo_dataset(source,root/'prepared')
            self.assertEqual(len(manifest),1)
            self.assertEqual(manifest[0]['size'],result['photo_preprocessing']['size'])
            item=json.loads(labels.read_text())['samples'][0]
            self.assertFalse(item['labeled'])
            self.assertEqual(item['size'],manifest[0]['size'])
            with self.assertRaisesRegex(ValueError,'đã tồn tại'):
                prepare_photo_dataset(source,root/'prepared')


if __name__=='__main__':
    unittest.main()
