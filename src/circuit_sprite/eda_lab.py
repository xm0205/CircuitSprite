"""Inject one fault into a new copy of the public CircuitSpriteLED fixture."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path

from .parser import parse_esch2, parse_v3_log

PAGE = Path("sch/LED/P1.esch2")
FILES = (Path("CircuitSpriteLED.eprj3"), PAGE.with_name("LED.ecfg"), PAGE)
FAULTS = ("open", "short", "resistance")


def verify(page):
    """Independent endpoint oracle for the three straight LED nets."""
    parsed = parse_esch2(page)
    parts = {c["attrs"]["Designator"]: c for c in parsed["components"]}
    pins = {f"{ref}.{p['number']}": (p["x"], p["y"])
            for ref, c in parts.items() for p in c["pins"]}
    expected = (("V1.1", "R1.1"), ("R1.2", "D1.1"), ("D1.2", "GND1.1"))
    if set(pins) != {name for pair in expected for name in pair} or parsed["warnings"]:
        raise ValueError("Unsupported LED fixture")
    groups = {point: {point} for point in pins.values()}
    for wire in parsed["wires"]:
        for line in wire["segments"]:
            a = line["startX"], line["startY"]
            b = line["endX"], line["endY"]
            group = groups.get(a, {a}) | groups.get(b, {b})
            for point in group:
                groups[point] = group
    faults = set()
    for index, (a, b) in enumerate(expected):
        if pins[b] not in groups[pins[a]]:
            faults.add("open")
        for pair in expected[:index]:
            if any(pins[p] in groups[pins[q]] for p in pair for q in (a, b)):
                faults.add("short")
    if parts["R1"]["attrs"]["Value"] != "330":
        faults.add("resistance")
    return faults


def create(source, output, fault):
    source, output = source.resolve(), output.resolve()
    if output.is_relative_to(source) or fault not in FAULTS or verify(source / PAGE):
        raise ValueError("Expected a clean LED source and a separate destination")
    text = (source / PAGE).read_text(encoding="utf-8").rstrip()
    records = {(r["type"], r["id"]): r["data"] for r in parse_v3_log(text)
               if r["doc_type"] == "SCH_PAGE"}
    if fault == "resistance":
        kind, rid = "ATTR", "a9"
        data = dict(records[kind, rid], value="3300")
    else:
        kind, rid = "LINE", "l1"
        data = dict(records[kind, rid], endX=260)
        if fault == "short":
            rid = "l3"
            data = dict(records[kind, "l0"], startX=180, endX=220)
    header = {"type": kind, "ticket": 91, "id": rid}
    record = "||".join(json.dumps(item, separators=(",", ":")) for item in (header, data))
    output.mkdir(parents=True)
    for name in FILES:
        dest = output / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if name == PAGE:
            dest.write_text(text.rstrip("|") + "|\n" + record, encoding="utf-8", newline="\n")
        else:
            shutil.copyfile(source / name, dest)
    page = output / PAGE
    if verify(page) != {fault}:
        raise ValueError("Unexpected fault set in copy")
    return page


def validate(page):
    result = subprocess.run(["lceda-pro", "format", "validate", "--file", str(page)],
                            capture_output=True, check=True, timeout=30)
    response = json.loads(result.stdout)
    if not response["ok"] or not response["value"]["ok"]:
        raise ValueError("EDA format validation failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("fault", choices=FAULTS)
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    try:
        page = create(args.source, args.output, args.fault)
        if args.validate:
            validate(page)
        print(json.dumps({"verified": args.fault, "format_valid": True if args.validate else None}))
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
