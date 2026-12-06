"""Optional structural constraints for a basic Chen-style ER diagram."""


def prune_basic_er_edges(graph, nodes):
    """Remove links involving attributes unless the other end is an entity.

    This deliberately excludes composite attributes and attributes attached to
    relationships, so callers must enable it explicitly.
    """
    shapes = {node['id']: node['shape'] for node in nodes}
    rejected = []
    for source, target in list(graph.edges()):
        pair = {shapes[source], shapes[target]}
        if pair in ({'oval'}, {'oval', 'diamond'}):
            rejected.append([min(source, target), max(source, target)])
            graph.remove_edge(source, target)
    rejected.sort()
    graph.graph['er_rejected_edges'] = rejected
    return rejected
