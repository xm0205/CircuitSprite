"""Offline, single-fault benchmark for a two-terminal LED design."""

import argparse
import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from random import Random
from time import perf_counter

FAULTS = ("open", "short", "resistance", "missing", "package", "reversed", "decoupling")


def swap_diode(pin, diode):
    return {diode + ".A": diode + ".K", diode + ".K": diode + ".A"}.get(pin, pin)


def inject(source, design, fault, rng):
    circuit = deepcopy(source)
    parts, links = circuit["parts"], circuit["links"]
    if fault == "open":
        links.pop(rng.randrange(len(links)))
    elif fault == "short":
        a, b = rng.sample(design["nets"], 2)
        links.append([rng.choice(a), rng.choice(b)])
    elif fault == "resistance":
        parts[design["resistor"]]["ohms"] = design["ohms"][1] * rng.randint(2, 10)
    elif fault in ("missing", "decoupling"):
        ref = design["decoupling"] if fault == "decoupling" else rng.choice(design["required"])
        del parts[ref]
        circuit["links"] = [pair for pair in links if not any(p.startswith(ref + ".") for p in pair)]
    elif fault == "package":
        parts[rng.choice(sorted(parts))]["package"] = "SOT-23"
    elif fault == "reversed":
        circuit["links"] = [[swap_diode(p, design["diode"]) for p in pair] for pair in links]
    elif fault != "clean":
        raise ValueError(fault)
    return circuit


def inspect(circuit, design):
    """Rule baseline. No seed, reference circuit or mutation labels."""
    parts = circuit["parts"]
    errors = set()
    if set(design["required"]) - parts.keys():
        errors.add("missing")
    if design["decoupling"] not in parts:
        errors.add("decoupling")
    resistor = parts.get(design["resistor"])
    lo, hi = design["ohms"]
    if resistor and not lo <= resistor["ohms"] <= hi:
        errors.add("resistance")
    for ref, part in parts.items():
        if part["package"] != design["packages"][ref]:
            errors.add("package")

    # Keep isolated pins in the comparison. Ignore pads of removed parts.
    net = {pin: i for i, pins in enumerate(design["nets"]) for pin in pins
           if "." not in pin or pin.split(".")[0] in parts}
    group = {pin: {pin} for pin in net}
    for a, b in circuit["links"]:
        joined = group[a] | group[b]
        for pin in joined:
            group[pin] = joined
    diode = design["diode"]
    if diode in parts:
        anode, cathode = diode + ".A", diode + ".K"
        if (group[anode] != group[cathode]
                and any(net[p] == net[cathode] for p in group[anode])
                and any(net[p] == net[anode] for p in group[cathode])):
            errors.add("reversed")
            net[anode], net[cathode] = net[cathode], net[anode]
    for a in net:
        for b in net:
            if net[a] == net[b] and b not in group[a]:
                errors.add("open")
            if net[a] != net[b] and b in group[a]:
                errors.add("short")
    return errors


def check_reference(source, design):
    """Independently require a tree for each net so every link is a bridge."""
    groups = [set(pins) for pins in design["nets"]]
    all_pins = set().union(*groups)
    parts = source["parts"]
    lo, hi = design["ohms"]
    if (len(groups) < 2 or len(all_pins) != sum(map(len, groups))
            or set(design["required"]) | {design["decoupling"]} != parts.keys()
            or not 0 < lo <= parts[design["resistor"]]["ohms"] <= hi
            or any(p["package"] != design["packages"][ref] or p["package"] == "SOT-23"
                   for ref, p in parts.items())
            or len(source["links"]) != len(all_pins) - len(groups)):
        raise ValueError("Unsupported reference design")
    for pins in groups:
        reached = {next(iter(pins))}
        while True:
            more = {p for pair in source["links"] if reached.intersection(pair) for p in pair}
            if more <= reached:
                break
            reached.update(more)
        if reached != pins:
            raise ValueError("Reference connectivity mismatch")


def run(sample, seed, diagnose=inspect, repair=None):
    design, source = sample["design"], sample["circuit"]
    if sample["split"] not in ("dev", "blind"):
        raise ValueError("Invalid split")
    check_reference(source, design)
    rng = Random(seed)
    rows = []
    tp = fp = fn = stable = fixed = added = 0
    elapsed = 0.0
    for case in ("clean", *FAULTS):
        circuit = inject(source, design, case, rng)
        truth = set() if case == "clean" else {case}
        runs = []
        for _ in range(2):
            data, rules = deepcopy(circuit), deepcopy(design)
            start = perf_counter()
            result = set(diagnose(data, rules))
            elapsed += perf_counter() - start
            if result - set(FAULTS):
                raise ValueError("Unknown diagnosis")
            runs.append(result)
        found = runs[0]
        stable += found == runs[1]
        tp += len(found & truth)
        fp += len(found - truth)
        fn += len(truth - found)
        row = {"expected": sorted(truth), "found": sorted(found), "stable": runs[0] == runs[1]}
        if repair and truth:
            candidate = repair(deepcopy(circuit), deepcopy(design), found.copy())
            remaining = inspect(candidate, design)
            fixed += candidate == source
            added += bool(remaining - truth)
            row["remaining"] = sorted(remaining)
        rows.append(row)
    n = len(rows)
    metrics = {
        "recall": tp / (tp + fn),
        "precision": tp / (tp + fp) if tp + fp else None,
        "false_positive_rate": fp / (n * len(FAULTS) - tp - fn),
        "repair_success_rate": fixed / (n - 1) if repair else None,
        "new_error_rate": added / (n - 1) if repair else None,
        "stability": stable / n,
        "mean_ms": elapsed * 1000 / (2 * n),
        "model_cost_usd": 0 if diagnose is inspect and not repair else None,
    }
    digest = sha256(json.dumps(sample, sort_keys=True).encode()).hexdigest()
    return {"schema": 1, "sample": digest, "split": sample["split"], "seed": seed,
            "metrics": metrics, "cases": rows}


def compare(current, baseline):
    if any(current[k] != baseline[k] for k in ("schema", "sample", "split", "seed")):
        raise ValueError("Incompatible benchmark reports")
    return {k: v - baseline["metrics"][k] for k, v in current["metrics"].items()
            if v is not None and baseline["metrics"][k] is not None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    try:
        report = run(json.loads(args.sample.read_text(encoding="utf-8-sig")), args.seed)
        if args.baseline:
            report["delta"] = compare(report, json.loads(args.baseline.read_text(encoding="utf-8")))
        result = json.dumps(report, indent=2)
        if args.output:
            with args.output.open("x", encoding="utf-8") as out:
                print(result, file=out)
        else:
            print(result)
    except (ValueError, OSError, KeyError, TypeError, IndexError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
