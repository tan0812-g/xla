import unittest
from pathlib import Path
import numpy as np
import cv2
from photo import prepare_photo, orient_and_crop, transform_point_for_crop, find_faint_blue_top_oval
from main import preprocess
from recognition import detect_uml_nodes,detect_er_nodes,remove_uml_frames,build_graph
from main import extract_graph
from evaluate import score
from image_io import read_image
import json


class PhotoTests(unittest.TestCase):
    def test_tilted_phone_notebook_lines_are_detected(self):
        image=read_image(Path(__file__).parent/'datasets'/'new_phone_holdout'/'anhchup2.jpg')
        crop=image[530:1380,500:1200]
        _,info=prepare_photo(crop,remove_rules=True)
        self.assertTrue(info['ruled_paper'])
        self.assertTrue(info['ruled_lines_removed'])

    def test_notebook_content_does_not_become_page_boundary(self):
        path=Path(__file__).parent/'datasets/new_handdrawn_flowchart/flowchart.png'
        image=cv2.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
        prepared,info=prepare_photo(image)
        self.assertFalse(info['page_rectified'])
        self.assertEqual(prepared.shape,image.shape)

    def test_blue_ink_separates_pen_from_notebook_grid(self):
        path=Path(__file__).parent/'datasets/new_handdrawn_flowchart/flowchart.png'
        image=cv2.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
        prepared,info=prepare_photo(image,blue_ink=True)
        self.assertFalse(info['page_rectified'])
        self.assertTrue(info['blue_ink_selected'])
        self.assertLess(info['blue_ink_pixel_fraction'],.1)
        _,nodes,_,_=extract_graph(prepared,uml=True,open_strokes=True,
                                 blue_ink=True,
                                 weak_top_oval=info['blue_ink_top_oval_proposal'])
        self.assertEqual(sum(node['shape']=='diamond' for node in nodes),4)
        self.assertEqual(len(nodes),10)
        self.assertTrue(any(node.get('source')=='faint_blue_outline' and
                            np.linalg.norm(np.array(node['center'])-[415,78])<14
                            for node in nodes))
        with self.assertRaisesRegex(ValueError,'không dùng cùng'):
            prepare_photo(image,blue_ink=True,remove_rules=True)

    def test_weak_blue_grid_without_oval_gives_no_proposal(self):
        page=np.full((960,720,3),190,np.uint8)
        for x in range(0,720,40):
            cv2.line(page,(x,0),(x,959),(185,181,180),1)
        for y in range(0,960,40):
            cv2.line(page,(0,y),(719,y),(185,181,180),1)
        cv2.rectangle(page,(300,150),(450,200),(160,90,90),2)
        self.assertIsNone(find_faint_blue_top_oval(page))

    def test_rotate_then_crop_uses_rotated_coordinates(self):
        image=np.zeros((120,200,3),np.uint8)
        image[20:40,30:50]=[10,20,30]
        rotated=orient_and_crop(image,270)
        self.assertEqual(rotated.shape,(200,120,3))
        cropped=orient_and_crop(image,270,(20,150,20,20))
        self.assertEqual(cropped.shape,(20,20,3))
        self.assertTrue(np.all(cropped==[10,20,30]))
        self.assertEqual(transform_point_for_crop([30,20],[200,120],270,(20,150,20,20)),[0,19])

    def test_rejects_crop_outside_rotated_image(self):
        image=np.zeros((200,300,3),np.uint8)
        with self.assertRaisesRegex(ValueError,'ngoài ảnh'):
            orient_and_crop(image,90,(100,0,120,150))
        with self.assertRaisesRegex(ValueError,'Góc xoay'):
            orient_and_crop(image,45)

    def test_no_visible_page_does_not_claim_rectification(self):
        image=np.full((500,700,3),235,np.uint8)
        corrected,info=prepare_photo(image)
        self.assertFalse(info['page_rectified'])
        self.assertEqual(corrected.shape,image.shape)

    def test_limits_large_photo_and_records_exact_scale(self):
        image=np.full((1200,900,3),235,np.uint8)
        corrected,info=prepare_photo(image,max_side=600)
        self.assertFalse(info['page_rectified'])
        self.assertEqual(info['page_size_before_resize'],[900,1200])
        self.assertEqual(info['size'],[450,600])
        self.assertEqual(info['resize_scale'],[.5,.5])
        self.assertEqual(corrected.shape,(600,450,3))

    def test_rectifies_paper_and_balances_shading(self):
        paper=np.full((500,350,3),240,np.uint8)
        cv2.rectangle(paper,(80,100),(270,180),(0,0,0),4)
        src=np.float32([[0,0],[349,0],[349,499],[0,499]])
        dst=np.float32([[90,80],[490,45],[520,640],[70,610]])
        matrix=cv2.getPerspectiveTransform(src,dst)
        warped=cv2.warpPerspective(paper,matrix,(600,700))
        mask=cv2.warpPerspective(np.full((500,350),255,np.uint8),matrix,(600,700))
        for background in (55,205,230):
            with self.subTest(background=background):
                canvas=np.full((700,600,3),background,np.uint8)
                canvas[mask>0]=warped[mask>0]
                corrected,info=prepare_photo(canvas)
                self.assertTrue(info['page_rectified'])
                self.assertGreater(corrected.shape[0],corrected.shape[1])
                self.assertLess(np.mean(preprocess(corrected)[0:20,0:20]),30)

    def test_uml_photo_simulation_keeps_graph(self):
        path=Path(__file__).parent/'datasets/activity_pdf/page_06_photo_simulated.png'
        data=np.frombuffer(path.read_bytes(),np.uint8)
        image=cv2.imdecode(data,cv2.IMREAD_COLOR)
        corrected,info=prepare_photo(image)
        self.assertTrue(info['page_rectified'])
        binary=preprocess(corrected)
        nodes=detect_uml_nodes(binary)
        graph=build_graph(nodes,remove_uml_frames(binary),.003)
        self.assertEqual([node['shape'] for node in nodes].count('end'),2)
        self.assertEqual(len(nodes),10)
        self.assertEqual(graph.number_of_edges(),9)

    def test_real_ruled_page_with_irregular_outline_rectifies(self):
        path=Path(__file__).parent/'datasets/phone_real_flowchart/anhthat.jpg'
        image=cv2.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
        corrected,info=prepare_photo(image)
        self.assertTrue(info['page_rectified'])
        self.assertEqual(info['boundary_method'],'edges')
        self.assertTrue(info['lighting_corrected'])
        self.assertTrue(info['ruled_paper'])
        self.assertGreater(corrected.shape[0],corrected.shape[1])
        xs=[corner[0] for corner in info['page_corners']]
        self.assertGreater(min(xs),100)
        self.assertLess(max(xs),1800)

    def test_rule_suppression_is_opt_in_on_real_page(self):
        path=Path(__file__).parent/'datasets/phone_real_flowchart/anhthat.jpg'
        image=cv2.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
        original,original_info=prepare_photo(image)
        cleaned,cleaned_info=prepare_photo(image,remove_rules=True)
        self.assertFalse(original_info['ruled_lines_removed'])
        self.assertTrue(cleaned_info['ruled_lines_removed'])
        self.assertEqual(original_info['page_corners'],cleaned_info['page_corners'])
        self.assertEqual(original.shape,cleaned.shape)
        self.assertGreater(np.count_nonzero(original!=cleaned),1000)

    def test_rule_suppression_does_not_change_plain_page(self):
        image=np.full((500,700,3),235,np.uint8)
        original,_=prepare_photo(image)
        cleaned,info=prepare_photo(image,remove_rules=True)
        self.assertFalse(info['ruled_paper'])
        self.assertFalse(info['ruled_lines_removed'])
        self.assertTrue(np.array_equal(original,cleaned))

    def test_rotated_phone_er_keeps_large_relationship_shapes(self):
        path=Path(__file__).parent/'datasets/phone_real_er/IMG_3261.jpg'
        image=cv2.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
        image=orient_and_crop(image,270,(45,400,1325,640))
        prepared,_=prepare_photo(image)
        nodes=detect_er_nodes(preprocess(prepared,adaptive=True,close_gaps=True))
        self.assertEqual(len(nodes),29)
        self.assertEqual(sum(node['shape']=='diamond' for node in nodes),3)
        self.assertEqual(sum(node['shape']=='rectangle' for node in nodes),5)
        for expected in ([706,291],[801,300],[925,239]):
            self.assertTrue(any(np.linalg.norm(np.array(node['center'])-expected)<13
                                and node['shape']=='oval' for node in nodes))
        self.assertFalse(any(node['shape']=='unknown' and node['bbox'][2]>400 for node in nodes))

    def test_hybrid_strokes_recovers_open_boxes_and_edges_on_real_page(self):
        folder=Path(__file__).parent/'datasets/phone_real_flowchart'
        image=cv2.imdecode(np.frombuffer((folder/'anhthat.jpg').read_bytes(),np.uint8),cv2.IMREAD_COLOR)
        prepared,info=prepare_photo(image,remove_rules=True)
        _,nodes,graph,_=extract_graph(prepared,uml=True,hybrid_strokes=True,
                                     ruled_photo=info['ruled_lines_removed'])
        sample=json.loads((folder/'labels.json').read_text(encoding='utf-8'))['samples'][0]
        width,height=info['page_size_before_resize']
        transform=cv2.getPerspectiveTransform(
            np.float32(info['page_corners']),
            np.float32([[0,0],[width-1,0],[width-1,height-1],[0,height-1]]))
        sx,sy=info['resize_scale']
        expected=[dict(node,center=[float(point[0]*sx),float(point[1]*sy)])
                  for node in sample['nodes']
                  for point in [cv2.perspectiveTransform(
                      np.float32([[node['center']]]),transform)[0,0]]]
        transformed=dict(sample,size=info['size'],nodes=expected)
        result=score(nodes,graph.edges(),transformed,min(info['size'])*.02)
        self.assertTrue(result['exact'])


if __name__=='__main__':
    unittest.main()
