"""Nhận dạng mẫu bằng đẳng cấu đồ thị có nhãn loại ký hiệu."""
import networkx as nx


TEMPLATES = {
    'linear_process': (
        {'end_a':'oval','process':'rectangle','end_b':'oval'},
        [('end_a','process'),('process','end_b')]),
    'decision_two_branches': (
        {'decision':'diamond','terminal_a':'oval','terminal_b':'oval','terminal_c':'oval'},
        [('decision','terminal_a'),('decision','terminal_b'),('decision','terminal_c')]),
    'two_process_branches': (
        {'junction':'oval','process_a':'rectangle','process_b':'rectangle',
         'terminal_a':'oval','terminal_b':'oval'},
        [('junction','process_a'),('junction','process_b'),
         ('process_a','terminal_a'),('process_b','terminal_b')]),
    'two_isolated_terminals': (
        {'terminal_a':'oval','terminal_b':'oval'}, []),
}


def recognize_template(graph):
    """So khớp toàn bộ đồ thị vô hướng, không suy ra hướng từ mẫu."""
    matches=[]
    for name,(shapes,edges) in TEMPLATES.items():
        if len(graph)!=len(shapes) or graph.number_of_edges()!=len(edges):
            continue
        template=nx.Graph()
        template.add_nodes_from((node,{'shape':shape}) for node,shape in shapes.items())
        template.add_edges_from(edges)
        matcher=nx.algorithms.isomorphism.GraphMatcher(
            graph,template,node_match=lambda actual,expected: actual.get('shape')==expected['shape'])
        if matcher.is_isomorphic():
            matches.append(dict(name=name,node_mapping={str(node):role for node,role in matcher.mapping.items()}))
    topology = None
    if not matches and len(graph) >= 2 and nx.is_connected(graph):
        degrees = dict(graph.degree())
        if max(degrees.values()) <= 2 and nx.is_tree(graph):
            topology = 'path_graph'
        elif all(degree == 2 for degree in degrees.values()):
            topology = 'cycle_graph'
        elif sum(degree == len(graph)-1 for degree in degrees.values()) == 1 and all(
                degree in (1, len(graph)-1) for degree in degrees.values()):
            topology = 'star_graph'
        elif nx.is_tree(graph):
            topology = 'tree_graph'
        if topology:
            matches.append(dict(name=topology, node_mapping={},
                                match_type='topology_only',
                                note='Matches connectivity pattern only; symbol shapes are not constrained.'))
    return dict(status='matched' if matches else 'no_match',matches=matches,
                method='Exact undirected graph isomorphism with shape labels',
                note='Mapping is one possible correspondence; symmetric nodes may be interchangeable. '
                     'Matching does not determine arrow directions or validate flowchart semantics.')
