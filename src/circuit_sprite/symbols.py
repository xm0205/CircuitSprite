"""Resolve embedded symbol pins into schematic page coordinates."""


def resolve_component(page, rid, data, attrs, symbols, warnings):
    values = {**(data.get("attrs") or {}), **attrs["SCH_PAGE", page, rid]}
    symbol = values.get("Symbol")
    part = data.get("partId")
    rotation = (data.get("rotation") or 0) % 360
    mirror = bool(data.get("isMirror"))
    component = {
        "id": rid, "page": page, "symbol": symbol, "partId": part,
        "x": data.get("x"), "y": data.get("y"), "rotation": rotation,
        "mirror": mirror, "attrs": values, "pins": [],
    }
    if symbol not in symbols:
        warnings.append(f"{page}/{rid}: unresolved symbol {symbol}")
        return component
    if rotation % 90 or component["x"] is None or component["y"] is None:
        warnings.append(f"{page}/{rid}: unsupported component transform")
        return component
    parts = {pin.get("partId") for _, pin in symbols[symbol] if pin.get("partId")}
    if parts and part not in parts and (part or len(parts) > 1):
        warnings.append(f"{page}/{rid}: unresolved part {part}")
        return component
    for pid, pin in symbols[symbol]:
        if part and pin.get("partId") and pin["partId"] != part:
            continue
        x, y = pin["x"], pin["y"]
        if mirror:
            x = -x
        for _ in range(int(rotation // 90)):
            x, y = -y, x
        properties = attrs["SYMBOL", symbol, pid]
        component["pins"].append({
            "id": pid, "number": properties.get("Pin Number"),
            "name": properties.get("Pin Name"), "attrs": properties,
            "x": component["x"] + x, "y": component["y"] + y,
        })
    return component
