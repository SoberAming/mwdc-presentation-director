"""Shared page contract. Positions are fractions of a fixed presentation canvas."""

from pathlib import Path
import hashlib
import json
import math
import re

ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")
KINDS = {"text", "node", "photo", "table", "chart", "rect", "polygon"}
DEFAULT = dict(
    font="Microsoft YaHei",
    size=20,
    ink="182726",
    align="left",
    valign="middle",
    bold=False,
    pad=0,
    line=1.23,
)
SIDES = ("top", "left", "bottom", "right")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def demand(ok, message):
    if not ok:
        raise ValueError(message)


def unique_ids(rows):
    ids = [r["id"] for r in rows]
    demand(
        all(ID.fullmatch(x) for x in ids) and len(ids) == len(set(ids)),
        f"Invalid or duplicate IDs: {ids}",
    )
    return set(ids)


def rgb(s):
    demand(isinstance(s, str) and re.fullmatch("[0-9A-Fa-f]{6}", s), f"Invalid RGB: {s}")
    return s


def style(doc, b):
    s = {**DEFAULT, **doc.get("roles", {}).get(b.get("role"), {}), **b.get("style", {})}
    for k in ("ink", "fill", "stroke", "accent", "muted", "stripe"):
        if k in s:
            rgb(s[k])
    demand(
        s["align"] in ("left", "center", "right") and s["valign"] in ("top", "middle", "bottom"),
        "Bad text alignment",
    )
    demand(s["size"] > 0 and s["line"] >= 1 and s["pad"] >= 0, "Invalid type metrics")
    return s


def load(path, planning=False, enable_appearance=True, enable_creation=True):
    path = Path(path).resolve()
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    demand(d.get("format") == "editable-artboards/1", "Unknown artboard format")
    w, h = d.get("canvas", [1280, 720])
    demand(all(math.isfinite(v) and 240 <= v <= 4096 for v in (w, h)), "Invalid design canvas")
    d["canvas"] = [w, h]
    unique_ids(d["pages"])
    demand(d["pages"], "Empty deck")
    for p in d["pages"]:
        demand(not any(k.startswith("_") for k in p), "Reserved internal page field")
        for b in p["blocks"]:
            demand(not any(k.startswith("_") for k in b), "Reserved internal object field")
            if b["kind"] == "photo":
                src = (path.parent / b["src"]).resolve()
                demand(src.is_file(), f"Missing image {src}")
                b["_path"] = src
    if enable_creation:
        from artboard_creation import prepare_creation
        prepare_creation(d)
    if enable_appearance:
        from artboard_appearance import prepare
        prepare(d)
    for p in d["pages"]:
        ids = unique_ids(p["blocks"])
        demand(
            ids and p.get("route", "auto") in ("native", "auto", "browser"), "Empty page or invalid route"
        )
        rgb(p.get("background", "FFFFFF"))
        if "background_end" in p:
            rgb(p["background_end"])
        kinds = {b["id"]: b["kind"] for b in p["blocks"]}
        for b in p["blocks"]:
            k = b["kind"]
            demand(k in KINDS, f"Unsupported editable object {k}")
            s = style(d, b)
            if k in ("node", "text"):
                demand(isinstance(b["text"], str), "Missing text")
            if k == "polygon":
                pts = b["points"]
                demand(
                    len(pts) >= 3
                    and all(len(pt) == 2 for pt in pts)
                    and all(min(v) == 0 and max(v) == 1 for v in zip(*pts)),
                    "Polygon vertices must span a unit frame",
                )
            if k == "photo":
                demand(
                    all(0 <= v <= 1 for v in b.get("focus", [0.5, 0.5]))
                    and len(b.get("focus", [0.5, 0.5])) == 2,
                    "Invalid photo focus",
                )
            if k == "table":
                rows, widths = b["rows"], b["widths"]
                demand(
                    rows and widths and all(len(row) == len(widths) for row in rows) and min(widths) > 0,
                    "Ragged table or missing widths",
                )
                heights = b.get("heights", [1] * len(rows))
                demand(len(heights) == len(rows) and min(heights) > 0, "Invalid row heights")
            if k == "chart":
                cats, vals = b["categories"], b["values"]
                if "legend" in b:
                    demand(isinstance(b["legend"], bool), "legend must be boolean")
                demand(
                    set(b.get("review_on_edit", [])) <= ids
                    and b["id"] not in b.get("review_on_edit", []),
                    "Unknown companion object for chart edits",
                )
                demand(
                    len(cats) == len(vals) > 0
                    and b["max"] > 0
                    and all(math.isfinite(v) and 0 <= v <= b["max"] for v in vals),
                    "Column chart needs a nonnegative, zero-based scale covering every value",
                )
                if "ratio_source" in b:
                    raw = b["ratio_source"]
                    ns, ds = raw["numerator"], raw["denominator"]
                    demand(
                        len(ns) == len(ds) == len(vals)
                        and all(
                            d > 0 and math.isclose(n / d, v, rel_tol=1e-12)
                            for n, d, v in zip(ns, ds, vals)
                        ),
                        "Rate disagrees with raw counts",
                    )
        edges = p.get("edges", [])
        demand(ids.isdisjoint(unique_ids(edges)), "Edge ID collides with block")
        for e in edges:
            demand(all(kinds.get(e[k]) == "node" for k in ("from", "to")), "Edges must bind to nodes")
            demand(
                e["start"] in SIDES
                and e["end"] in SIDES
                and e.get("path", "straight") in ("straight", "elbow"),
                "Invalid edge route",
            )
        for key, areas in p.get("layouts", {}).items():
            demand(ID.fullmatch(key) and set(areas) == ids, f"{p['id']}/{key}: missing or surplus object")
            for x, y, bw, bh in areas.values():
                demand(
                    min(x, y) >= 0 and min(bw, bh) > 0 and x + bw <= w + 0.001 and y + bh <= h + 0.001,
                    f"Out of bounds on {p['id']}/{key}",
                )
        demand(planning or p.get("layouts"), "Page needs a layout")
        if "scrim" in p:
            from artboard_scrim import validate
            validate(p)
    return d


def layout_name(p):
    if len(p["layouts"]) == 1:
        return next(iter(p["layouts"]))
    demand(
        p.get("choice") in p["layouts"] and p.get("reason", "").strip(),
        f"Select a composition and record why on {p['id']}",
    )
    return p["choice"]


def needs_browser(p):
    route = p.get("route", "auto")
    if route != "auto":
        return route == "browser"
    if len(p["layouts"]) > 1 or p.get("review") in ("crop", "reading-order", "text-flow"):
        return True
    return any(
        b["kind"] == "photo" or b["kind"] == "text" and (len(b["text"]) >= 70 or b.get("fit_height"))
        for b in p["blocks"]
    )


def port(box, side):
    x, y, w, h = box
    return {
        "top": (x + w / 2, y),
        "left": (x, y + h / 2),
        "bottom": (x + w / 2, y + h),
        "right": (x + w, y + h / 2),
    }[side]


def crop(src_ratio, frame_ratio, focus):
    removed_x = max(0, 1 - frame_ratio / src_ratio)
    removed_y = max(0, 1 - src_ratio / frame_ratio)
    return (
        removed_x * focus[0],
        removed_y * focus[1],
        removed_x * (1 - focus[0]),
        removed_y * (1 - focus[1]),
    )


def weights(seq, total):
    return [v * total / sum(seq) for v in seq]


def formatted(b, value):
    default = ".0f" if count_axis(b) else ".1f"
    return format(value, b.get("number_format", default))


def count_axis(chart):
    if "integer_ticks" in chart:
        demand(isinstance(chart["integer_ticks"], bool), "integer_ticks must be boolean")
        return chart["integer_ticks"]
    return chart.get("excel_format") in ("0", "#,##0") and all(
        float(v).is_integer() for v in chart["values"]
    )


def axis_step(chart):
    maximum = chart["max"]
    integral = count_axis(chart)
    if "major_unit" in chart:
        step = chart["major_unit"]
    elif integral:
        exponent = max(0, math.floor(math.log10(max(1, maximum / 3))))
        candidates = [n * 10**exponent for n in (1, 2, 5, 10)]
        step = min(candidates, key=lambda n: abs(maximum/n - 3.5))
    else:
        step = maximum / 3
    demand(isinstance(step, (float, int)) and not isinstance(step, bool) and math.isfinite(step)
           and step > 0 and maximum / step <= 100, "Invalid chart scale or too many ticks")
    if integral:
        demand(float(step).is_integer(), "Count axis requires a whole major unit")
    return step


def geometry(layout):
    return {k: list(v) for k, v in layout.items()}


def asset_hashes(doc):
    return {
        f"{p['id']}/{b['id']}": sha(b["_path"])
        for p in doc["pages"]
        for b in p["blocks"]
        if b["kind"] == "photo"
    }
