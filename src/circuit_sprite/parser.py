"""Minimal parser for EasyEDA Pro V3 append-only log files (.esch2 / .epcb2).

Each non-empty line has the shape:
    { "type": "TYPE", "id": "ID", "ticket": 1 }||{ "key": "value" }|
Records with the same (doc_uuid, type, id) keep the highest ticket.
Inner payload `""` marks a deleted record.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def parse_v3_log(text: str) -> list[dict[str, Any]]:
    """Replay a V3 log stream and return live records grouped by document section."""
    current_doc_uuid = ""
    current_doc_type = ""
    latest: dict[tuple[str, str, str], tuple[int, str, Any]] = {}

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
            current_doc_uuid = str(data.get("uuid") or rec_id)
            current_doc_type = str(data.get("docType") or data.get("type") or "")
            continue

        key = (current_doc_uuid, rec_type, rec_id)
        prev = latest.get(key)
        if prev is None or ticket >= prev[0]:
            latest[key] = (ticket, current_doc_type, data)

    live: list[dict[str, Any]] = []
    for (doc_uuid, rec_type, rec_id), (ticket, doc_type, data) in latest.items():
        if data == "" or data is None:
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
    """Parse a single .esch2 file (or the first .esch2 inside a directory)."""
    target = path
    if path.is_dir():
        candidates = sorted(path.rglob("*.esch2"))
        if not candidates:
            raise FileNotFoundError(f"No .esch2 found under {path}")
        target = candidates[0]

    records = parse_v3_log(target.read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    wire_groups: dict[str, dict[str, Any]] = {}

    for rec in records:
        if rec["doc_type"] != "SCH_PAGE":
            continue
        rec_type = rec["type"]
        counts[rec_type] = counts.get(rec_type, 0) + 1
        if rec_type == "WIRE":
            wire_groups.setdefault(
                rec["id"], {"id": rec["id"], "net": None, "segments": []}
            )

    for rec in records:
        if rec["doc_type"] != "SCH_PAGE" or not isinstance(rec["data"], dict):
            continue
        data = rec["data"]
        if rec["type"] == "LINE":
            group_id = data.get("lineGroup")
            if group_id in wire_groups:
                wire_groups[group_id]["segments"].append(
                    {
                        "id": rec["id"],
                        "startX": data.get("startX"),
                        "startY": data.get("startY"),
                        "endX": data.get("endX"),
                        "endY": data.get("endY"),
                        "yAxisDirection": data.get("yAxisDirection", "down"),
                    }
                )
        elif rec["type"] == "ATTR" and data.get("key") == "NET":
            parent_id = data.get("parentId")
            if parent_id in wire_groups:
                wire_groups[parent_id]["net"] = data.get("value")

    return {
        "file": str(target),
        "sch_page_counts": counts,
        "wires": list(wire_groups.values()),
    }
