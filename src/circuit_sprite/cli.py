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

    args = parser.parse_args(argv)
    if args.command == "inspect":
        from .parser import parse_esch2

        print(json.dumps(parse_esch2(args.path), ensure_ascii=False, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
