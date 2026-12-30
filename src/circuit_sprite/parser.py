"""Minimal parser for EasyEDA Pro V3 append-only log files (.esch2 / .epcb2).

Each non-empty line has the shape:
    { "type": "TYPE", "id": "ID", "ticket": 1 }||{ "key": "value" }|
Records with the same (doc_uuid, type, id) keep the highest ticket.
An empty payload or `""` marks a deleted record.
"""

from __future__ import annotations

import json
from math import isfinite
from pathlib import Path
from collections import defaultdict
from typing import Any


from .symbols import resolve_component


def _unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate object key")
    return result


def _finite_number(text):
    value = float(text)
    if not isfinite(value):
        raise ValueError("non-finite number")
    return value


_decoder = json.JSONDecoder(object_pairs_hook=_unique_object, parse_constant=_finite_number,
                            parse_float=_finite_number)


def _section_records(text: str, source: str):
    """Document context is local to a file, even when symbol histories are shared."""
    current_doc_uuid = current_doc_type = client = ""
    for number, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        where = f"{source}: line {number}"
        meta_str, sep, data_str = line.partition("||")
        if not sep:
            raise ValueError(f"{where}: missing record separator")
        data_str = data_str.removesuffix("|")
        try:
            meta = _decoder.decode(meta_str)
            data = _decoder.decode(data_str) if data_str.strip() else None
        except ValueError as exc:
            raise ValueError(f"{where}: invalid JSON ({exc})") from None
        if not isinstance(meta, dict):
            raise ValueError(f"{where}: expected record metadata object")
        rec_type, rec_id, ticket = meta.get("type"), meta.get("id"), meta.get("ticket")
        if not isinstance(rec_type, str) or not rec_type or type(ticket) is not int or ticket < 0:
            raise ValueError(f"{where}: invalid record type or ticket")
        if rec_type in ("DOCHEAD", "DOCTYPE"):
            if not isinstance(data, dict):
                raise ValueError(f"{where}: invalid document header")
            client = str(data.get("client", ""))
            current_doc_uuid = data.get("uuid") or rec_id
            current_doc_type = data.get("docType") or data.get("type")
            if not all(isinstance(v, str) and v for v in (current_doc_uuid, current_doc_type)):
                raise ValueError(f"{where}: missing document identity")
            continue
        if not current_doc_uuid:
            raise ValueError(f"{where}: missing document header")
        if rec_type != "DELETE_DOC" and (not isinstance(rec_id, str) or not rec_id):
            raise ValueError(f"{where}: invalid record ID")
        if data_str.strip() and data != "" and rec_type in {"WIRE", "LINE", "COMPONENT", "PIN", "NET", "ATTR"}:
            if not isinstance(data, dict):
                raise ValueError(f"{where}: expected {rec_type} object")
            for key in ("parentId", "key", "lineGroup"):
                if key in data and not isinstance(data[key], str):
                    raise ValueError(f"{where}: invalid {rec_type}.{key}")
        yield current_doc_type, current_doc_uuid, client, rec_type, rec_id, ticket, data


def parse_v3_log(text: str) -> list[dict[str, Any]]:
    """Replay a V3 log stream and return live records grouped by document section."""
    return _replay(_section_records(text, "log"))


def _replay(records):
    latest = {}
    deleted = set()
    for current_doc_type, current_doc_uuid, client, rec_type, rec_id, ticket, data in records:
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
    records = _replay(record for f in files
                      for record in _section_records(f.read_text(encoding="utf-8-sig"), f.name))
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
        elif data.get("lineGroup"):
            result["warnings"].append(f"{uid}/{rid}: unresolved wire {data['lineGroup']}")
    for (uid, rid), group in groups.items():
        group["net"] = attrs["SCH_PAGE", uid, rid].get("NET")
    result["wires"] = list(groups.values())
    return result
