"""Minimal CLI entry point for CircuitSprite."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="circuit-sprite",
        description="电路精灵 · CircuitSprite CLI",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_inspect = sub.add_parser("inspect", help="解析 .eprj3 工程或 .esch2 文件")
    p_inspect.add_argument("path", type=Path, help=".eprj3 目录或 .esch2 文件路径")

    p_trace = sub.add_parser("trace", help="按同网导线端点追踪静态路径")
    p_trace.add_argument("path", type=Path)
    p_trace.add_argument("--net", required=True)
    p_trace.add_argument("--start", type=float, nargs=2, required=True)
    p_trace.add_argument("--end", type=float, nargs=2, required=True)
    p_trace.add_argument("--drop-segment", help="仅在内存中移除一个线段，不改源文件")

    audit = sub.add_parser("audit", help="对照独立设计要求检查连接")
    audit.add_argument("path", type=Path)
    audit.add_argument("design", type=Path)
    args = parser.parse_args(argv)
    if args.command == "audit":
        from .parser import parse_esch2
        from .topology import check
        try:
            design = json.loads(args.design.read_text(encoding="utf-8-sig"))
            result = check(parse_esch2(args.path), design)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    if args.command == "trace":
        from .parser import parse_esch2
        from .trace import trace_net
        try:
            if not args.path.is_file() or args.path.suffix.lower() != ".esch2":
                raise ValueError("trace requires one explicit .esch2 file")
            result = trace_net(parse_esch2(args.path), args.net, tuple(args.start),
                               tuple(args.end), args.drop_segment)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.command == "inspect":
        from .parser import parse_esch2

        try:
            result = parse_esch2(args.path)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
