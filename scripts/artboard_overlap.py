"""Detect foreground text collisions; whitespace shared by two frames is harmless."""

from itertools import combinations
from unicodedata import east_asian_width
from artboard_model import demand, style


def text_ids(page):
    return {b["id"] for b in page["blocks"] if b["kind"] in {"node", "text"} and b["text"].strip()}


def allowed_pairs(page, layout):
    ids = text_ids(page)
    approved = set()
    for entry in page.get("intentional_overlaps", []):
        names = entry["objects"]
        demand(
            isinstance(names, list) and len(names) == 2 and len(set(names)) == 2 and set(names) <= ids,
            f"{page['id']}: overlap must name two distinct foreground text objects",
        )
        demand(
            isinstance(entry.get("reason"), str) and entry["reason"].strip(),
            "Explain the intended overlap",
        )
        scope = entry.get("layout")
        demand(scope is None or scope in page["layouts"], "Unknown overlap layout")
        if scope is None or layout == scope:
            approved.add(frozenset(names))
    return approved


def intersection(a, b):
    x = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    y = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(0, x), max(0, y)


def approximate_lines(block, box, face):
    """Conservative visible line bands for native-only builds. Office shaping can differ."""
    from ledger_layout import measured_face

    x, y, w, h = box
    size, pad = face["size"], face["pad"]
    usable = max(1, w - 2 * pad)
    font = measured_face(face["font"], size, face["bold"])
    widths = []
    for para in block["text"].split("\n"):
        width = 0
        for ch in para:
            advance = (
                font.getlength(ch) / 4
                if font
                else size * (1 if east_asian_width(ch) in ("W", "F") else 0.58)
            )
            if width and width + advance > usable:
                widths.append(width)
                width = 0
            width += advance
        widths.append(min(width, usable))
    step = size * face["line"]
    total = step * len(widths)
    top = {"top": y + pad, "middle": y + (h - total) / 2, "bottom": y + h - pad - total}[face["valign"]]
    for i, width in enumerate(widths):
        if width > 0:
            left = {"left": x + pad, "center": x + (w - width) / 2, "right": x + w - pad - width}[
                face["align"]
            ]
            yield [left, top + i * step + (step - size * 0.82) / 2, width, size * 0.82]


def check(doc, page, layout, boxes, fragments=None):
    """Raise on significant intersecting line bands, naming the exact pair and layout."""
    names = text_ids(page)
    exceptions = allowed_pairs(page, layout)
    by_id = {b["id"]: b for b in page["blocks"]}
    lines = {}
    for a, b in combinations(sorted(names), 2):
        if frozenset((a, b)) in exceptions or min(intersection(boxes[a], boxes[b])) < 2:
            continue
        for k in (a, b):
            if k not in lines:
                if fragments is None:
                    lines[k] = list(approximate_lines(by_id[k], boxes[k], style(doc, by_id[k])))
                else:
                    lines[k] = fragments[k]["fragments"]
        for first in lines[a]:
            for second in lines[b]:
                w, h = intersection(first, second)
                if w >= max(2, 0.22 * min(first[3], second[3])) and h >= max(
                    2, 0.28 * min(first[3], second[3])
                ):
                    raise ValueError(
                        f"{page['id']}/{layout}: foreground text overlap between {a} and {b} ({w:.1f} x {h:.1f} px)"
                    )
