import glob
import json
import unittest
from pathlib import Path

from graph_fusion import fuse_model_directions
from vlm_recognize import evaluate_symbol_graph


class GraphFusionTests(unittest.TestCase):
    def test_anhw1_directions_use_unique_graph_match(self):
        root=Path(__file__).parent
        paths=glob.glob(str(root/'results/web_holdout_anhw1_consensus/trials/*/standard/result.json'))
        model=root/'results/web_holdout_anhw1_model_webp/result.json'
        image=root/'datasets/web_holdout_anhw1/anhw1.webp'
        labels=root/'datasets/web_holdout_anhw1/labels.json'
        if not paths or not all(p.is_file() for p in (model,image,labels)):
            self.skipTest('Thiếu ảnh và đầu ra anhw1')
        geometric=json.loads(Path(paths[0]).read_text(encoding='utf-8'))
        raw=json.loads(model.read_text(encoding='utf-8'))
        proposal=fuse_model_directions(geometric,raw)
        self.assertIsNotNone(proposal)
        measured=evaluate_symbol_graph(proposal,labels,image)
        self.assertTrue(measured['exact'])
        self.assertTrue(measured['flow']['direction_exact'])

    def test_ambiguous_mapping_is_rejected(self):
        geometric={'nodes':[{'id':i,'shape':'rectangle'} for i in range(3)],
                   'edges':[{'from':0,'to':1},{'from':1,'to':2}]}
        model={'nodes':[{'id':str(i),'kind':'action'} for i in range(3)],
               'edges':[{'from':'0','to':'1'},{'from':'1','to':'2'}]}
        self.assertIsNone(fuse_model_directions(geometric,model))


if __name__=='__main__':
    unittest.main()
