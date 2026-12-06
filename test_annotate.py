import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

from annotate import AnnotationEditor
from evaluate import evaluate


class AnnotateTests(unittest.TestCase):
    def test_direction_clicks_add_reverse_remove_and_cleanup(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            image=np.full((200,300,3),255,np.uint8)
            cv2.ellipse(image,(70,90),(40,25),0,0,360,(0,0,0),3)
            cv2.ellipse(image,(230,90),(40,25),0,0,360,(0,0,0),3)
            cv2.imwrite(str(folder/'arrows.png'),image)
            root=tk.Tk();root.withdraw()
            try:
                editor=AnnotationEditor(root,folder)
                editor.click(SimpleNamespace(x=70,y=90))
                editor.click(SimpleNamespace(x=230,y=90))
                editor.mode.set('direction')
                editor.click(SimpleNamespace(x=70,y=90))
                editor.click(SimpleNamespace(x=230,y=90))
                self.assertEqual(editor.sample()['edges'],[[0,1]])
                self.assertEqual(editor.sample()['directed_edges'],[[0,1]])
                editor.click(SimpleNamespace(x=230,y=90))
                editor.click(SimpleNamespace(x=70,y=90))
                self.assertEqual(editor.sample()['directed_edges'],[[1,0]])
                editor.undo()
                self.assertEqual(editor.sample()['directed_edges'],[[0,1]])
                editor.mark_no_arrows()
                self.assertEqual(editor.sample()['directed_edges'],[])
                editor.undo()
                self.assertEqual(editor.sample()['directed_edges'],[[0,1]])
                editor.mode.set('edge')
                editor.click(SimpleNamespace(x=70,y=90))
                editor.click(SimpleNamespace(x=230,y=90))
                self.assertEqual(editor.sample()['edges'],[])
                self.assertEqual(editor.sample()['directed_edges'],[])
                editor.undo()
                self.assertEqual(editor.sample()['directed_edges'],[[0,1]])
                editor.delete_node(SimpleNamespace(x=230,y=90))
                self.assertEqual(editor.sample()['directed_edges'],[])
            finally:
                root.destroy()

    def test_click_save_undo_confirm_and_evaluate(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            image = np.full((200, 300, 3), 255, np.uint8)
            cv2.ellipse(image, (70, 90), (40, 25), 0, 0, 360, (0,0,0), 3)
            cv2.ellipse(image, (230, 90), (40, 25), 0, 0, 360, (0,0,0), 3)
            cv2.imwrite(str(folder/'đồ thị.png'), image)
            root = tk.Tk()
            root.withdraw()
            try:
                editor = AnnotationEditor(root, folder)
                editor.click(SimpleNamespace(x=70, y=90))
                editor.click(SimpleNamespace(x=230, y=90))
                self.assertEqual(len(editor.sample()['nodes']), 2)
                editor.shape.set('rectangle')
                editor.click(SimpleNamespace(x=70, y=90))
                self.assertEqual(len(editor.sample()['nodes']), 2)
                self.assertEqual(editor.sample()['nodes'][0]['shape'], 'rectangle')
                editor.undo()
                self.assertEqual(editor.sample()['nodes'][0]['shape'], 'oval')
                editor.mode.set('edge')
                editor.click(SimpleNamespace(x=70, y=90))
                editor.click(SimpleNamespace(x=230, y=90))
                self.assertEqual(editor.sample()['edges'], [[0, 1]])
                editor.delete_node(SimpleNamespace(x=230, y=90))
                self.assertEqual(len(editor.sample()['nodes']), 1)
                self.assertEqual(editor.sample()['edges'], [])
                editor.undo()
                self.assertEqual(editor.sample()['edges'], [[0, 1]])
                editor.undo()
                self.assertEqual(editor.sample()['edges'], [])
                editor.click(SimpleNamespace(x=70, y=90))
                editor.click(SimpleNamespace(x=230, y=90))
                editor.confirm()
                self.assertTrue(editor.sample()['labeled'])
                self.assertEqual(editor.data, __import__('json').loads(editor.labels_path.read_text()))
                report = evaluate(editor.labels_path, folder/'evaluation')
                self.assertEqual(report['summary']['images'], 1)
                # Ảnh cố ý không có đường nối, nên nhãn cạnh làm đánh giá thất bại.
                self.assertEqual(report['summary']['exact_graphs'], 0)
            finally:
                root.destroy()


if __name__ == '__main__':
    unittest.main()
