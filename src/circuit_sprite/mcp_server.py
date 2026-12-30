"""Read-only MCP tools for one explicitly chosen local schematic snapshot."""

import argparse
import json
from pathlib import Path

from .parser import parse_esch2
from .topology import build_graph, check, route


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("design", type=Path)
    args = parser.parse_args()
    try:
        from mcp.server.fastmcp import FastMCP
        from mcp.types import ToolAnnotations
    except ModuleNotFoundError as exc:
        if exc.name != "mcp":
            raise
        parser.error('Install with python -m pip install ".[mcp]"')

    try:
        parsed = parse_esch2(args.project)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    design = json.loads(args.design.read_text(encoding="utf-8-sig"))
    report = check(parsed, design)
    pins = report["pins"]
    graph = build_graph(parsed["wires"], set(pins.values()), design.get("scopes", {}))
    server = FastMCP("CircuitSprite")
    readonly = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

    @server.tool(annotations=readonly)
    def audit() -> dict[str, object]:
        """Check declared nets on the startup snapshot. Electrical safety is unverified."""
        return report

    @server.tool(annotations=readonly)
    def component(ref: str) -> dict[str, object]:
        """Select a unique designator such as R1. Returns evidence, not editor state."""
        matches = [c for c in parsed["components"] if c["attrs"].get("Designator") == ref]
        if len(matches) != 1:
            raise ValueError("Unknown or ambiguous designator")
        part = matches[0]
        return dict(ref=ref, page=part["page"], id=part["id"], symbol=part["symbol"],
                    x=part["x"], y=part["y"], rotation=part["rotation"], mirror=part["mirror"],
                    value=part["attrs"].get("Value"),
                    pins=[{k: pin[k] for k in ("id", "number", "name", "x", "y")}
                          for pin in part["pins"]])

    @server.tool(annotations=readonly)
    def path(start: str, end: str) -> dict[str, object]:
        """Find wire and label edges between exact pin names, e.g. R1.2 and D1.1."""
        if start not in pins or end not in pins:
            raise ValueError("Unknown or ambiguous pin")
        edges = route(graph, pins[start], pins[end])
        return dict(pins=[start, end], reachable=edges is not None, edges=edges or [],
                    electrical="unverified")

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
