import json
import unittest
from pathlib import Path
import cv2

from evaluate import score,score_directions
from direction import orient_edges
from image_io import read_image
from main import preprocess
from recognition import detect_uml_nodes,remove_uml_frames,bridge_uml_crossings,build_graph


class PhotoStressTests(unittest.TestCase):
    def test_four_camera_variants_preserve_uml_graph(self):
        folder=Path(__file__).parent/'datasets/photo_stress/prepared'
        samples=json.loads((folder/'labels.json').read_text())['samples']
        self.assertEqual(len(samples),4)
        for truth in samples:
            with self.subTest(image=truth['image']):
                image=read_image(folder/truth['image'])
                binary=remove_uml_frames(preprocess(image))
                nodes=detect_uml_nodes(binary,cv2.cvtColor(image,cv2.COLOR_BGR2GRAY))
                clean=bridge_uml_crossings(binary)
                graph=build_graph(nodes,clean,.003,.03)
                tolerance=min(image.shape[:2])*.02
                self.assertTrue(score(nodes,graph.edges(),truth,tolerance)['exact'])
                directions=score_directions(nodes,orient_edges(nodes,graph,clean,_scale=500),truth,tolerance)
                self.assertEqual(directions['wrong_directions'],0)
                self.assertEqual(directions['correct_directions'],9)


if __name__=='__main__':
    unittest.main()
