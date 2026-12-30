"""Static endpoint-only tracing within a named net. Not electrical simulation."""
from collections import defaultdict, deque
from math import isfinite


def trace_net(schematic, net, start, end, drop_segment=None):
    pages = {w.get("page") for w in schematic["wires"] if w["net"] == net and w["segments"]}
    if len(pages) > 1:
        raise ValueError("trace requires a single page per net; use audit for cross-page labels")
    edges = []
    for wire in schematic["wires"]:
        if wire["net"] != net:
            continue
        for s in wire["segments"]:
            xy = [s.get(k) for k in ("startX", "startY", "endX", "endY")]
            if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not isfinite(v) for v in xy):
                raise ValueError(f"Malformed coordinates in segment {s['id']}")
            edges.append((s["id"], tuple(xy[:2]), tuple(xy[2:])))
    if not edges:
        raise ValueError(f"No drawable segments for net {net!r}")
    if drop_segment is not None and sum(i == drop_segment for i, _, _ in edges) != 1:
        raise ValueError(f"Unknown or non-unique segment {drop_segment!r} on net {net!r}")
    vertices = {v for _, a, b in edges for v in (a,b)}
    if start not in vertices or end not in vertices:
        raise ValueError("Start and end must be exact existing segment endpoints")
    adj = defaultdict(list)
    for i,a,b in edges:
        if i != drop_segment:
            adj[a].append((b,i))
            adj[b].append((a,i))
    previous = {start: None}
    queue = deque([start])
    while queue:
        u = queue.popleft()
        for v,i in sorted(adj[u]):
            if v not in previous:
                previous[v] = (u,i)
                queue.append(v)
    path=[]
    if end in previous:
        cursor=end
        while cursor != start:
            prior,i=previous[cursor]
            path.append({"segment_id":i,"from":list(prior),"to":list(cursor)})
            cursor=prior
        path.reverse()
    return {"net":net,"reachable":end in previous,"start":list(start),"end":list(end),
            "path":path,"reachable_vertices":[list(v) for v in sorted(previous)],
            "segment_count":len(edges),"active_segment_count":len(edges)-int(drop_segment is not None),
            "injected_fault":{"type":"open_segment","segment_id":drop_segment} if drop_segment is not None else None,
            "method":"static_same_net_endpoint_bfs",
            "limits":"Explicit endpoints only; not component, junction, label, or SPICE simulation."}
