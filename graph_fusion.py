"""Map a model's directed graph onto geometrically detected symbol boxes."""

from itertools import islice

import networkx as nx


KIND_SHAPE={'initial':'oval','final':'oval','terminal':'oval','start':'oval',
            'end':'oval','decision':'diamond','merge':'diamond',
            'process':'rectangle','action':'rectangle',
            'input':'parallelogram','output':'parallelogram','data':'parallelogram'}


def fuse_model_directions(geometric, model):
    """Return a provisional directed graph only for a unique typed isomorphism."""
    geometric_nodes=geometric['nodes']
    model_nodes=model['nodes']
    if len(geometric_nodes)!=len(model_nodes) or len(geometric_nodes)<3:
        return None
    photo_graph=nx.Graph()
    model_graph=nx.Graph()
    for node in geometric_nodes:
        photo_graph.add_node(node['id'],shape=node['shape'])
    for node in model_nodes:
        shape=KIND_SHAPE.get(node['kind'])
        if shape is None:
            return None
        model_graph.add_node(node['id'],shape=shape)
    for edge in geometric['edges']:
        photo_graph.add_edge(edge['from'],edge['to'])
    for edge in model['edges']:
        model_graph.add_edge(edge['from'],edge['to'])
    if (photo_graph.number_of_edges()!=len(geometric['edges']) or
            model_graph.number_of_edges()!=len(model['edges']) or
            photo_graph.number_of_edges()!=model_graph.number_of_edges()):
        return None
    matcher=nx.isomorphism.GraphMatcher(
        photo_graph,model_graph,node_match=lambda a,b:a['shape']==b['shape'])
    mappings=list(islice(matcher.isomorphisms_iter(),2))
    if len(mappings)!=1:
        return None
    model_to_photo={model_id:photo_id for photo_id,model_id in mappings[0].items()}
    edges=[{'from':model_to_photo[edge['from']],
            'to':model_to_photo[edge['to']],
            'label':edge.get('label',''),
            'direction':'model_hypothesis',
            'flow_from':model_to_photo[edge['from']],
            'flow_to':model_to_photo[edge['to']],
            'flow_basis':'unique_typed_graph_isomorphism'}
           for edge in model['edges']]
    return {'nodes':[dict(node) for node in geometric_nodes],
            'edges':edges,'node_count':len(geometric_nodes),
            'edge_count':len(edges),
            'direction_status':'automatic_proposal_needs_review',
            'model_to_geometric_ids':model_to_photo,
            'note':'Vị trí và loại khung do hình học; hướng cung do mô hình sau ghép đồ thị duy nhất. Mũi tên cần kiểm tra trên ảnh.'}
