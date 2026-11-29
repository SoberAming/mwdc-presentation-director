"""Measure named, axis-aligned visible edges in hash-bound slide renders."""
import json
import math
from pathlib import Path
import re
import sys

from PIL import Image, ImageChops


def number(value, label):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{label} must be a finite non-negative number")
    return value


def visible_edge(image, region, side):
    """Return a half-open ink boundary. Reject a mask clipped at the measured edge."""
    box = region["box"]
    if len(box) != 4 or not all(type(v) in (float, int) and 0 <= v <= 1 for v in box):
        raise ValueError("region.box must contain four normalized coordinates")
    coords = tuple(round(value * extent) for value, extent in zip(box, image.size * 2))
    if coords[0] >= coords[2] or coords[1] >= coords[3]:
        raise ValueError("empty or inverted region")
    color = region["color"]
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("region.color must be #RRGGBB")
    tolerance = region.get("tolerance", 0)
    if type(tolerance) is not int or not 0 <= tolerance < 255:
        raise ValueError("region.tolerance must be an integer in [0,254]")
    rgb = tuple(bytes.fromhex(color[1:]))
    crop = image.crop(coords)
    diff = ImageChops.difference(crop, Image.new("RGB", crop.size, rgb))
    r, g, b = diff.split()
    delta = ImageChops.lighter(ImageChops.lighter(r, g), b)
    ink = delta.point([255 if i <= tolerance else 0 for i in range(256)]).getbbox()
    if ink is None:
        raise ValueError("no matching ink in region")
    index = ("left", "top", "right", "bottom").index(side)
    if ink[index] == (0, 0, crop.width, crop.height)[index]:
        raise ValueError(f"ink touches {side} crop edge; widen or isolate the measured region")
    return coords[index % 2] + ink[index]


def measure(image, regions, rule, widths, slide_size):
    kind = rule["kind"]
    if kind == "align":
        side = rule["side"]
        if side not in ("left", "right", "top", "bottom"):
            raise ValueError("align.side must be left, right, top, or bottom")
        axis = "x" if side in ("left", "right") else "y"
    else:
        axis = rule["axis"]
    if axis not in ("x", "y"):
        raise ValueError("only x or y axis readings are supported")
    dim = 0 if axis == "x" else 1
    pixels_per_point = image.size[dim] / (slide_size[dim] * 72)
    items = rule["items"]
    count = {"align": 2, "gap": 2, "balance": 3}.get(kind)
    if not count or not isinstance(items, list) or len(items) != count or len(set(items)) != count:
        raise ValueError("invalid kind or wrong number of distinct region IDs")
    start, stop = ("left", "right") if axis == "x" else ("top", "bottom")

    def edge(item, side):
        return visible_edge(image, regions[item], side)

    def gap(first, second):
        return edge(second, start) - edge(first, stop)

    result = {"kind": kind, "items": items}
    if kind == "align":
        offset = edge(items[1], side) - edge(items[0], side)
        result["signed_offset_px"] = offset
        return result, abs(offset) <= number(rule["max_pt"], "max_pt") * pixels_per_point
    minimum = number(rule.get("min_pt", 0), "min_pt")
    if "min_widths" in rule or "stroke" in rule:
        factor = number(rule["min_widths"], "min_widths")
        minimum = max(minimum, factor * widths[rule["stroke"]])
    gaps = [gap(a, b) for a, b in zip(items, items[1:])]
    result.update(gaps_px=gaps, required_gap_pt=minimum)
    ok = min(gaps) >= minimum * pixels_per_point
    if "max_pt" in rule:
        maximum = number(rule["max_pt"], "max_pt")
        if maximum < minimum:
            raise ValueError("maximum gap is smaller than effective minimum")
        ok = ok and max(gaps) <= maximum * pixels_per_point
    if kind == "balance":
        tolerance = number(rule["max_difference_pt"], "max_difference_pt") * pixels_per_point
        ok = ok and abs(gaps[0] - gaps[1]) <= tolerance
    return result, ok


def check_optics(path, digest, deck, slide_size, namespaces):
    # Share the existing capture/read_receipt provenance checks with other quality gates.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "quality"))
    try:
        from render_evidence import read_receipt
    finally:
        sys.path.pop(0)
    path = Path(path)
    spec = json.loads(path.read_text(encoding="utf-8-sig"))
    frames = read_receipt(path.parent / spec["render_receipt"], digest)
    pages = spec["pages"]
    if not isinstance(pages, dict) or not pages:
        raise ValueError("optical manifest must select at least one page")
    report = {"scope": "declared ink regions and explicit native strokes only", "checks": [], "errors": []}
    for key, plan in pages.items():
        slide = int(key)
        if str(slide) != key or slide not in deck or slide not in frames:
            raise ValueError(f"page {key} missing from deck or render receipt")
        shapes, duplicates = deck[slide]
        widths = {}
        seen = set()
        checks = plan.get("checks", [])
        strokes = plan.get("strokes", [])
        if not isinstance(checks, list) or not isinstance(strokes, list) or not (checks or strokes):
            raise ValueError(f"page {slide} has no valid checks or strokes")
        for stroke in strokes:
            name = stroke["shape"]
            if name in seen:
                raise ValueError(f"page {slide} duplicate stroke {name!r}")
            seen.add(name)
            entry = {"slide": slide, "shape": name, "role": stroke["role"]}
            try:
                if name in duplicates or name not in shapes or not str(stroke["role"]).strip():
                    raise ValueError("missing/ambiguous top-level shape or unspecified role")
                line = shapes[name][0].find("p:spPr/a:ln", namespaces)
                if line is None or line.get("w") is None or line.find("a:noFill", namespaces) is not None:
                    raise ValueError("line width missing, inherited, or invisible")
                width = int(line.attrib["w"]) / 12700
                lo, hi = (number(v, "range_pt") for v in stroke["range_pt"])
                if lo > hi or width <= 0:
                    raise ValueError("invalid line width or role range")
                widths[name] = width
                entry.update(actual_pt=width, range_pt=[lo, hi], passed=lo <= width <= hi)
            except (ValueError, KeyError, TypeError) as error:
                entry.update(passed=False, reason=str(error))
            report["checks"].append(entry)
            if not entry["passed"]:
                report["errors"].append(f"slide {slide}: stroke {name!r}: {entry.get('reason', 'width outside role range')}")
        with Image.open(frames[slide]) as frame:
            if abs((frame.width / frame.height) / (slide_size[0] / slide_size[1]) - 1) > .005:
                raise ValueError(f"page {slide}: render aspect ratio disagrees with deck")
            image = frame.convert("RGB")
        identifiers = set()
        for rule in checks:
            label = rule["id"]
            if not isinstance(label, str) or not label.strip() or label in identifiers:
                raise ValueError(f"page {slide}: missing/duplicate check ID")
            identifiers.add(label)
            entry = {"slide": slide, "id": label}
            try:
                values, ok = measure(image, plan["regions"], rule, widths, slide_size)
                entry.update(values, passed=ok)
            except (ValueError, KeyError, TypeError, IndexError) as error:
                entry.update(passed=False, reason=str(error))
            report["checks"].append(entry)
            if not entry["passed"]:
                report["errors"].append(f"slide {slide}: optical {label!r}: {entry.get('reason', 'visible boundary outside chosen tolerance')}")
    return report
