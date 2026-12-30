"""Minimal parser for EasyEDA Pro V3 append-only log files (.esch2 / .epcb2).

Each non-empty line has the shape:
    { "type": "TYPE", "id": "ID", "ticket": 1 }||{ "key": "value" }|
Records with the same (doc_uuid, type, id) keep the highest ticket.
An empty payload or `""` marks a deleted record.
"""

from __future__ import annotations

import json
from pathlib import Path
from collections import defaultdict
from typing import Any


from .symbols import resolve_component


def parse_v3_log(text: str) -> list[dict[str, Any]]:
    """Replay a V3 log stream and return live records grouped by document section."""
    current_doc_uuid = ""
    current_doc_type = ""
    client = ""
    latest = {}
    deleted = set()

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or "||" not in line:
            continue
        meta_str, data_str = line.split("||", 1)
        if data_str.endswith("|"):
            data_str = data_str[:-1]
        meta = json.loads(meta_str)
        data = None if not data_str.strip() else json.loads(data_str)
        rec_type = str(meta.get("type", ""))
        rec_id = str(meta.get("id", ""))
        ticket = int(meta.get("ticket", 0))

        if rec_type in ("DOCHEAD", "DOCTYPE") and isinstance(data, dict):
            client = str(data.get("client", ""))
            current_doc_uuid = str(data.get("uuid") or rec_id)
            current_doc_type = str(data.get("docType") or data.get("type") or "")
            continue

        if rec_type == "DELETE_DOC":
            deleted.add((current_doc_type, current_doc_uuid))
            continue
        key = (current_doc_type, current_doc_uuid, rec_type, rec_id)
        prev = latest.get(key)
        if prev is None or ticket > prev[0] or (ticket == prev[0] and client <= prev[1]):
            latest[key] = (ticket, client, data)

    live: list[dict[str, Any]] = []
    for (doc_type, doc_uuid, rec_type, rec_id), (ticket, _, data) in latest.items():
        if (doc_type, doc_uuid) in deleted or data == "" or data is None:
            continue
        live.append(
            {
                "doc_uuid": doc_uuid,
                "doc_type": doc_type,
                "type": rec_type,
                "id": rec_id,
                "ticket": ticket,
                "data": data,
            }
        )
    return live


def parse_esch2(path: Path) -> dict[str, Any]:
    """Read one page file or all page files within one project."""
    files = sorted(path.rglob("*.esch2")) if path.is_dir() else [path]
    if not files:
        raise FileNotFoundError(f"No .esch2 found under {path}")
    records = parse_v3_log("\n".join(f.read_text(encoding="utf-8-sig") for f in files))
    counts = defaultdict(int)
    groups = {}
    attrs = defaultdict(dict)
    symbols = defaultdict(list)
    pages = []
    result = {"file": str(path), "sch_page_counts": counts, "components": [],
              "nets": [], "attrs": [], "warnings": []}

    for rec in records:
        doc, uid, kind, rid, data = (rec[k] for k in ("doc_type", "doc_uuid", "type", "id", "data"))
        if not isinstance(data, dict):
            continue
        if kind == "ATTR" and "key" in data:
            attrs[doc, uid, data.get("parentId")][data["key"]] = data.get("value")
        if doc == "SYMBOL":
            pins = symbols[uid]
            if kind == "PIN":
                pins.append((rid, data))
        elif doc == "SCH_PAGE":
            counts[kind] += 1
            if kind == "WIRE":
                groups[uid, rid] = {"page": uid, "id": rid, "net": None, "segments": []}
            elif kind in ("NET", "ATTR"):
                result["nets" if kind == "NET" else "attrs"].append(
                    {**data, "page": uid, "id": rid})
            elif kind in ("LINE", "COMPONENT"):
                pages.append((uid, kind, rid, data))

    for uid, kind, rid, data in pages:
        if kind == "COMPONENT":
            result["components"].append(resolve_component(
                uid, rid, data, attrs, symbols, result["warnings"]))
        elif (uid, data.get("lineGroup")) in groups:
            groups[uid, data["lineGroup"]]["segments"].append({
                "id": rid, "startX": data.get("startX"), "startY": data.get("startY"),
                "endX": data.get("endX"), "endY": data.get("endY"),
                "yAxisDirection": data.get("yAxisDirection", "down"),
            })
    for (uid, rid), group in groups.items():
        group["net"] = attrs["SCH_PAGE", uid, rid].get("NET")
    result["wires"] = list(groups.values())
    return result
