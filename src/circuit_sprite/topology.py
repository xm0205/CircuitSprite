"""Audit independent pin groups against observed geometry and explicit labels."""
from collections import defaultdict, deque
from fractions import Fraction
from math import isfinite


def point(page, x, y):
    if any(type(n) not in (int, float) or not isfinite(n) for n in (x, y)):
        raise ValueError("Non-finite or missing coordinate")
    return page, x, y


def build_graph(wires, points, scopes):
    graph = defaultdict(list)
    labels = {}
    labeled = set()
    segments = []
    for wire in wires:
        page = wire["page"]
        for s in wire["segments"]:
            a = point(page, s["startX"], s["startY"])
            b = point(page, s["endX"], s["endY"])
            if a != b:
                points.update((a, b))
                segments.append((a, b, s["id"], wire))

    def connect(a, b, segment, wire, label=None):
        for u, v in ((a, b), (b, a)):
            graph[u].append(dict(start=u, end=v, segment_id=segment,
                                 wire_id=wire, label=label))

    for a, b, sid, wire in segments:
        page, x, y = a
        # Bounds alone suffice on axis-aligned segments. Use the written decimal
        # coordinates on diagonals so a near miss never becomes a junction.
        diagonal = x != b[1] and y != b[2]
        if diagonal:
            x0, y0 = Fraction(str(x)), Fraction(str(y))
            dx, dy = Fraction(str(b[1])) - x0, Fraction(str(b[2])) - y0
        # Only explicit endpoints or pins split a line. Interior crossings stay separate.
        cuts = sorted(p for p in points if p[0] == page
                      and min(x, b[1]) <= p[1] <= max(x, b[1])
                      and min(y, b[2]) <= p[2] <= max(y, b[2])
                      and (not diagonal or (Fraction(str(p[1])) - x0) * dy
                           == (Fraction(str(p[2])) - y0) * dx))
        for u, v in zip(cuts, cuts[1:]):
            connect(u, v, sid, wire["id"])
        name = wire.get("net")
        if name and (page, wire["id"]) not in labeled:
            labeled.add((page, wire["id"]))
            scope = scopes.get(name, "page")
            if scope not in ("page", "project"):
                raise ValueError("Expected page or project label scope")
            key = (page if scope == "page" else None, name)
            anchor = labels.setdefault(key, a)
            if anchor != a:
                connect(anchor, a, None, None, name)
    return graph


def route(graph, start, end):
    queue = deque([start])
    previous = {start: None}
    while queue:
        u = queue.popleft()
        if u == end:
            edges = []
            while previous[u]:
                edges.append(previous[u])
                u = previous[u]["start"]
            return edges[::-1]
        for edge in graph[u]:
            v = edge["end"]
            if v not in previous:
                previous[v] = edge
                queue.append(v)
    return None


def check(parsed, design):
    if not isinstance(design, dict) or not isinstance(design.get("nets"), dict) or not design["nets"]:
        raise ValueError("Expected a nonempty nets object")
    pins = {}
    pending = list(parsed["warnings"])
    references = defaultdict(list)
    for part in parsed["components"]:
        ref = part["attrs"].get("Designator")
        if ref:
            references[ref].append(part)
    ambiguous = set()
    for ref, parts in references.items():
        if len(parts) < 2:
            continue
        ids = {part.get("partId") for part in parts}
        symbols = {part.get("symbol") for part in parts}
        if len(ids) != len(parts) or not all(ids) or len(symbols) != 1 or not all(symbols):
            ambiguous.add(ref)
            pending.append(f"Duplicate designator {ref}")
    duplicate = set()
    for component in parsed["components"]:
        ref = component["attrs"].get("Designator")
        if ref in ambiguous:
            continue
        for pin in component["pins"]:
            if not ref or not pin["number"]:
                pending.append(f"Unidentified pin {component['id']}/{pin['id']}")
                continue
            key = f"{ref}.{pin['number']}"
            if key in pins:
                duplicate.add(key)
            pins[key] = point(component["page"], pin["x"], pin["y"])
    for key in sorted(duplicate):
        pins.pop(key)
        pending.append(f"Ambiguous pin {key}")
    scopes = design.get("scopes", {})
    if not isinstance(scopes, dict):
        raise ValueError("Expected scopes object")
    graph = build_graph(parsed["wires"], set(pins.values()), scopes)
    issues, paths, assigned = [], [], {}
    for net, names in design["nets"].items():
        if not isinstance(names, list) or len(names) < 2:
            raise ValueError("Each expected net needs at least two pins")
        known = []
        for name in names:
            if not isinstance(name, str) or not name or name in assigned:
                raise ValueError(f"Invalid or repeated pin {name}")
            assigned[name] = net
            if name not in pins:
                pending.append(f"Unresolved pin {name}")
                continue
            known.append(name)
            if not graph[pins[name]] and list(pins.values()).count(pins[name]) == 1:
                issues.append(dict(kind="floating", pins=[name], expected=net))
        for target in known[1:]:
            start = known[0]
            edges = route(graph, pins[start], pins[target])
            if edges is None:
                issue = dict(kind="open", pins=[start, target], expected=net)
                for origin in (start, target):
                    at = pins[origin]
                    candidates = [e for e in graph[at] if e["segment_id"] is not None
                                  and e["end"] not in pins.values() and len(graph[e["end"]]) == 1]
                    if len(candidates) == 1:
                        issue["stub"] = candidates[0]
                        break
                issues.append(issue)
            else:
                paths.append(dict(pins=[start, target], edges=edges))
    values = design.get("values", {})
    if not isinstance(values, dict):
        raise ValueError("Expected values object")
    for ref, expected in values.items():
        matches = references[ref]
        if len(matches) != 1 or not matches[0]["attrs"].get("Value"):
            pending.append(f"Missing or ambiguous value for {ref}")
            continue
        part = matches[0]
        actual = part["attrs"]["Value"]
        if actual != expected:
            issues.append(dict(kind="value_mismatch", component=ref, page=part["page"],
                               id=part["id"], expected=expected, actual=actual,
                               pins=[n for n in pins if n.startswith(ref + ".")]))
    seen = {}
    shorts = {}
    for name, net in assigned.items():
        if name not in pins:
            continue
        for other, group in seen.items():
            if group == net:
                continue
            edges = route(graph, pins[other], pins[name])
            if edges is not None:
                pair = (group, net)
                if pair not in shorts or len(edges) < len(shorts[pair]["edges"]):
                    shorts[pair] = dict(kind="short", pins=[other, name],
                                        expected=[group, net], edges=edges)
        seen[name] = net
    issues.extend(shorts.values())
    allowed = design.get("allow_floating", [])
    if not isinstance(allowed, list) or any(not isinstance(n, str) or not n.strip() for n in allowed):
        raise ValueError("Expected allow_floating to list nonempty pin names")
    if any(n in assigned for n in allowed):
        raise ValueError("Allowed floating pins must be separate from required pins")
    for name in sorted(set(allowed) - pins.keys()):
        pending.append(f"Unresolved allow_floating pin {name}")
    for name in sorted(set(pins) - assigned.keys() - set(allowed)):
        pending.append(f"No design rule for {name}")
    return dict(schema=1, pins=pins, paths=paths, issues=issues, pending=pending,
                electrical="unverified")
