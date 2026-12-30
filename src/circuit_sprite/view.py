"""Generate a self-contained local topology inspection view."""

import argparse
import json
from base64 import b64encode
from xml.etree import ElementTree
from pathlib import Path

from .parser import parse_esch2
from .topology import check


def symbol_layer(svg):
    """Use a matching EDA export as an image. Redraw wires from current geometry."""
    root = ElementTree.parse(svg).getroot()
    bounds = list(map(float, root.attrib["viewBox"].split()))
    for parent in root.iter():
        for child in list(parent):
            if child.get("c_partid") == "wire":
                parent.remove(child)
    return {"bounds": bounds, "image": b64encode(ElementTree.tostring(root)).decode("ascii")}


def render(parsed, design, svg=None):
    report = check(parsed, design)
    data = {
        "wires": parsed["wires"],
        "parts": [{"page": c["page"], "x": c["x"], "y": c["y"],
                   "ref": c["attrs"]["Designator"]} for c in parsed["components"]
                  if c["attrs"].get("Designator") and c["pins"]],
        "report": report,
    }
    if svg:
        pages = {w["page"] for w in parsed["wires"]} | {p[0] for p in report["pins"].values()}
        if len(pages) != 1:
            raise ValueError("Use one page per SVG")
        data["background"] = symbol_layer(svg)
    template = Path(__file__).with_name("web") / "view.html"
    data["wisp"] = b64encode(template.with_name("wisp.png").read_bytes()).decode("ascii")
    payload = json.dumps(data, allow_nan=False).replace("<", r"\u003c")
    return template.read_text(encoding="utf-8").replace("__DATA__", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("design", type=Path)
    parser.add_argument("--svg", type=Path, help="matching single-page EDA export")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("--output must be an .html file")
    try:
        html = render(parse_esch2(args.project), json.loads(args.design.read_text(encoding="utf-8-sig")), args.svg)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    args.output.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
