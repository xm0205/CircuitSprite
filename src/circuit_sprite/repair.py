"""Review and adopt the fixed CircuitSpriteLED R1 correction on a fresh copy."""

import argparse
import json
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from .eda_lab import FILES, PAGE, validate, verify
from .parser import parse_v3_log

TARGET_OHMS = "330"


def preview(source):
    if {p.relative_to(source) for p in source.rglob("*.esch2")} != {PAGE}:
        raise ValueError("Expected only the single LED schematic")
    digest = sha256()
    for name in FILES:
        digest.update(sha256((source / name).read_bytes()).digest())
    page = source / PAGE
    records = [r for r in parse_v3_log(page.read_text(encoding="utf-8"))
               if r["doc_type"] == "SCH_PAGE"]
    supply = [r["data"].get("value") for r in records if r["type"] == "ATTR"
              and r["data"].get("parentId") == "c0" and r["data"].get("key") == "Value"]
    if supply != ["3V3"]:
        raise ValueError("Expected unchanged LED supply 3V3")
    values = [r for r in records if r["type"] == "ATTR"
              and r["data"].get("parentId") == "c1" and r["data"].get("key") == "Value"]
    if (len(values) != 1 or values[0]["id"] != "a9" or values[0]["ticket"] != 91
            or values[0]["data"]["value"] != "3300" or verify(page) != {"resistance"}):
        raise ValueError("Expected only the CircuitSpriteLED R1 resistance fault")
    return {"component": "R1", "attribute": "a9", "before": "3300", "after": TARGET_OHMS,
            "unit": "ohm", "sha256": digest.hexdigest()}


def adopt(source, output, approved):
    output = output.absolute()
    if output.exists() or output.is_symlink() or output.resolve().is_relative_to(source.resolve()):
        raise ValueError("Choose a new directory outside the source")
    if preview(source)["sha256"] != approved:
        raise ValueError("Source changed or preview digest mismatch")
    with TemporaryDirectory(dir=output.parent) as root:
        copy = Path(root) / "candidate"
        for name in FILES:
            dest = copy / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, dest)
        plan = preview(copy)
        if plan["sha256"] != approved:
            raise ValueError("Source changed or preview digest mismatch")
        page = copy / PAGE
        records = parse_v3_log(page.read_text(encoding="utf-8"))
        attr = next(r for r in records if r["doc_type"] == "SCH_PAGE"
                    and r["type"] == "ATTR" and r["id"] == plan["attribute"])
        header = {"type": "ATTR", "ticket": 92, "id": attr["id"]}
        data = dict(attr["data"], value=plan["after"])
        record = "||".join(json.dumps(item, separators=(",", ":")) for item in (header, data))
        with page.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write("|\n" + record)
        if verify(page):
            raise ValueError("Repair failed LED verification")
        validate(page)
        copy.rename(output)
    return dict(plan, verified=True, format_valid=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--adopt", type=Path, metavar="NEW_DIRECTORY")
    parser.add_argument("--approve", metavar="PREVIEW_SHA256")
    args = parser.parse_args()
    if bool(args.adopt) != bool(args.approve):
        parser.error("--adopt and --approve must be used together")
    try:
        result = adopt(args.source, args.adopt, args.approve) if args.adopt else preview(args.source)
        print(json.dumps(result))
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
