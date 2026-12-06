"""Regression checks for user-supplied blue ballpoint phone photos."""
from pathlib import Path
import unittest

from blue_ink_geometry import recognize_blue_graph
from image_io import read_image
from recognize_auto import usable_blue_graph
from vlm_recognize import evaluate_symbol_graph


DATA = Path(__file__).parent/'datasets'/'phone_holdout_3'


@unittest.skipUnless((DATA/'anht5.jpg').exists() and (DATA/'anht6.jpg').exists(),
                     'Phone photo fixtures unavailable')
class BlueInkGeometryTests(unittest.TestCase):
    def test_faint_backside_diagram_does_not_replace_front_ink(self):
        image=DATA/'anht5.jpg'
        graph=recognize_blue_graph(read_image(image))
        result=evaluate_symbol_graph(graph,DATA/'labels.json',image)
        self.assertTrue(result['exact'])
        self.assertTrue(result['flow']['direction_exact'])
        self.assertTrue(usable_blue_graph(graph))

    def test_partial_blue_detection_does_not_override_another_photo(self):
        graph=recognize_blue_graph(read_image(DATA/'anht6.jpg'))
        self.assertFalse(usable_blue_graph(graph))


if __name__=='__main__':
    unittest.main()
