"""Audit the horizontal anchors of selected captions and the occupied span of a figure group."""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops
from optical_titles import check_pair, digest, read
from precision import check_num, select, snapshot


class NeedsReview(Exception):
    """Requested bounds cannot be established from current evidence."""


def horizontal_anchor(left, right, align):
    return {"left": left, "center": (left + right) / 2, "right": right}[align]


def physical_align(spec):
    direction = spec.get("direction", "ltr")
    if direction not in ("ltr", "rtl"):
        raise ValueError("direction must be ltr or rtl")
    align = spec["align"]
    if align == "start":
        return "left" if direction == "ltr" else "right"
    if align == "end":
        return "right" if direction == "ltr" else "left"
    if align not in ("left", "center", "right"):
        raise ValueError("unknown caption alignment")
    return align


def tolerance(spec, key, default):
    value = check_num(spec.get(key, default))
    if value <= 0:
        raise ValueError(key + " must be positive")
    return value


def painted_box(folder, receipt, canvas):
    for field in ("visible", "erased"):
        if digest(folder / receipt[field]) != receipt[field + "_sha256"]:
            raise ValueError("render changed: " + receipt[field])
    with Image.open(folder / receipt["visible"]) as on, Image.open(folder / receipt["erased"]) as off:
        if on.size != off.size or abs(on.width / on.height - canvas[0] / canvas[1]) > .005:
            raise ValueError("render size mismatch")
        delta = ImageChops.difference(on.convert("RGB"), off.convert("RGB")).split()
        mask = ImageChops.lighter(ImageChops.lighter(delta[0], delta[1]), delta[2])
        box = mask.point(lambda v: 255 if v >= 12 else 0).getbbox()
        if box is None:
            raise NeedsReview("no distinct pixels at this resolution")
        factors = [canvas[0] / on.width, canvas[1] / on.height] * 2
        left, top, right, bottom = [p * factor for p, factor in zip(box, factors)]
    x, y, w, h = receipt["rect_pt"]
    if min(left - x, top - y, x + w - right, y + h - bottom) < -2:
        raise NeedsReview("visible changes extend outside the shape; inspect shadows, rotation or other changes")
    return left, top, right - left, bottom - top


class Audit:
    def __init__(self, deck, render_dir=None):
        self.objects, _, self.canvas = snapshot(deck)
        self.sha = digest(deck)
        self.requested = set()
        self.renders = Path(render_dir) if render_dir else None
        self.rows = {}
        if self.renders is not None:
            receipt = read(self.renders / "optical-render.json")
            if receipt["source_sha256"] != self.sha or any(
                abs(a - b) > .05 for a, b in zip(receipt["slide_size_pt"], self.canvas)
            ):
                raise ValueError("render belongs to a different deck or canvas")
            for item in receipt["objects"]:
                key = item["page"], item["id"], item.get("measure", "text")
                if key in self.rows:
                    raise ValueError("duplicate render receipt object")
                self.rows[key] = item

    def object(self, page, selector):
        if type(page) is not int or page < 1:
            raise ValueError("page must be a positive integer")
        if not (isinstance(selector, str) and selector.strip() or type(selector) is int and selector > 0):
            raise ValueError("select a nonempty object name or a positive shape ID")
        ref = {"page": page, "name" if isinstance(selector, str) else "id": selector}
        return self.objects[select(self.objects, ref)]

    def request(self, obj, mode):
        key = obj["page"], int(obj["id"]), mode
        self.requested.add(key)
        return self.rows.get(key)

    def bounds(self, page, selector):
        if isinstance(selector, dict):
            edge = selector.get("edge", "frame")
            selector = selector["object"]
        else:
            edge = "frame"
        obj = self.object(page, selector)
        if edge == "frame":
            if obj["rect_pt"] is None:
                raise NeedsReview("transformed or inherited frame; measure in the target renderer")
            return obj["rect_pt"]
        if edge != "painted":
            raise ValueError("edge must be frame or painted")
        receipt = self.request(obj, "art")
        if receipt is None:
            raise NeedsReview("painted extent needs paired object export")
        return painted_box(self.renders, receipt, self.canvas)

    def caption(self, spec):
        page = spec["page"]
        obj = self.object(page, spec["caption"])
        if not obj["text"].strip() or not obj["rect_pt"] or not obj["margins_pt"]:
            raise NeedsReview("select an unrotated, native caption text object")
        receipt = self.request(obj, "text")
        x, _, w, _ = self.bounds(page, spec["picture"])
        align = physical_align(spec)
        target = horizontal_anchor(x, x + w, align) + check_num(spec.get("offset_pt", 0))
        left, _, width, _ = obj["rect_pt"]
        inset_l, _, inset_r, _ = obj["margins_pt"]
        actual = horizontal_anchor(left + inset_l, left + width - inset_r, align)
        ok = abs(actual - target) <= tolerance(spec, "tolerance_pt", 1.5)
        # Explicit paragraph alignment is required for a geometry-only determination.
        # Inherited alignment is resolved visually when paired renders are supplied.
        alignments = obj["alignments"]
        inherited = len(alignments) != obj["paragraph_count"]
        para_ok = all(a == {"left": "l", "center": "ctr", "right": "r"}[align] for a in alignments)
        result = dict(page=page, caption_id=int(obj["id"]), caption_name=obj["name"],
                      align=align, native_alignments=alignments, target_pt=round(target, 3),
                      text_anchor_pt=round(actual, 3), frame_error_pt=round(actual - target, 3),
                      state="pass" if ok and para_ok else "fail", ink="unmeasured")
        if (inherited or self.renders is not None) and receipt is None and result["state"] == "pass":
            result.update(state="review", reason="explicit alignment or matching caption render missing")
        if receipt is not None:
            measured = check_pair(self.renders, receipt, self.canvas)
            if measured["state"] != "measured":
                if result["state"] != "fail":
                    result["state"] = "review"
                result["reason"] = measured["reason"]
            else:
                errors = []
                for line in measured["lines"]:
                    l, _, r, _ = line["ink_ltrb_pt"]
                    errors.append(round(horizontal_anchor(l, r, align) - target, 3))
                result.update(ink="measured", line_ink_errors_pt=errors)
                if max(map(abs, errors)) > tolerance(spec, "ink_tolerance_pt", 3):
                    result["state"] = "fail"
        return result

    def group(self, spec):
        page = spec["page"]
        left, right = map(check_num, spec.get("frame_pt", [0, self.canvas[0]]))
        if not 0 <= left < right <= self.canvas[0] + .01:
            raise ValueError("frame_pt needs left and right rails inside the slide")
        mode = spec["balance"]
        if mode not in ("center", "offset"):
            raise ValueError("balance must be center or offset")
        if mode == "offset" and (not spec.get("reason", "").strip() or "offset_pt" not in spec):
            raise ValueError("an intentional offset requires a reason and signed offset_pt")
        if mode == "center" and "offset_pt" in spec:
            raise ValueError("use balance=offset for intentional offsets")
        shift = check_num(spec.get("offset_pt", 0))
        members = spec["members"]
        if not members:
            raise ValueError("group needs at least one meaningful member")
        ids = [self.object(page, m["object"] if isinstance(m, dict) else m)["id"] for m in members]
        if len(ids) != len(set(ids)):
            raise ValueError("a figure group repeats the same object")
        boxes = []
        pending = []
        for member in members:
            try:
                boxes.append(self.bounds(page, member))
            except NeedsReview as exc:
                pending.append(str(exc))
        if pending:
            raise NeedsReview("; ".join(dict.fromkeys(pending)))
        l = min(box[0] for box in boxes)
        r = max(box[0] + box[2] for box in boxes)
        midpoint = (l + r) / 2
        # The weighted center is a descriptive size proxy, not a visual salience score.
        mass = sum(w * h for x, y, w, h in boxes)
        centroid = sum((x + w / 2) * w * h for x, y, w, h in boxes) / mass
        difference = midpoint - ((left + right) / 2 + shift)
        tol = tolerance(spec, "tolerance_pt", 2)
        ok = abs(difference) <= tol and l >= left - tol and r <= right + tol
        return dict(page=page, balance=mode, reason=spec.get("reason"), state="pass" if ok else "fail",
                    rail_left_gap_pt=round(l - left, 3), rail_right_gap_pt=round(right - r, 3),
                    slide_left_gap_pt=round(l, 3), slide_right_gap_pt=round(self.canvas[0] - r, 3),
                    occupied_center_pt=round(midpoint, 3), target_center_error_pt=round(difference, 3),
                    rectangle_area_center_pt=round(centroid, 3))


def audit(deck, plan, renders=None):
    tool = Audit(deck, renders)
    if not plan.get("captions") and not plan.get("groups"):
        raise ValueError("no figure-caption pairs or groups to check")
    report = {"source_sha256": tool.sha, "canvas_pt": tool.canvas}
    for key, method in (("captions", tool.caption), ("groups", tool.group)):
        rows = []
        for spec in plan.get(key, []):
            try:
                rows.append(method(spec))
            except NeedsReview as exc:
                rows.append(dict(page=spec["page"], state="review", reason=str(exc), spec=spec))
        report[key] = rows
    states = [s["state"] for key in ("captions", "groups") for s in report[key]]
    report["status"] = "CHECK_SELECTED_BOUNDS" if all(s == "pass" for s in states) else "REVIEW"
    selection = {"objects": [dict(page=p, id=i, measure=m) for p, i, m in sorted(tool.requested)]}
    return report, selection


def protect_inputs(inputs, outputs):
    taken = [p.resolve() for p in inputs if p is not None]
    for path in outputs:
        if path is None:
            continue
        current = path.resolve()
        for other in taken:
            if current == other or (current.exists() and other.exists() and current.samefile(other)):
                raise ValueError("report and selection files must be distinct from all inputs and each other")
        taken.append(current)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deck", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--renders", type=Path, help="directory from export_optical.ps1")
    parser.add_argument("--selection", type=Path, help="emit the necessary paired-render selection")
    args = parser.parse_args()
    try:
        inputs = [args.deck, args.plan]
        if args.renders:
            receipt = args.renders / "optical-render.json"
            inputs.append(receipt)
            for obj in read(receipt)["objects"]:
                inputs.extend([args.renders / obj["visible"], args.renders / obj["erased"]])
        protect_inputs(inputs, [args.out, args.selection])
        result, selections = audit(args.deck, read(args.plan), args.renders)
        for path, data in [(args.out, result), (args.selection, selections)]:
            if path:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (ValueError, KeyError, OSError) as exc:
        sys.exit(str(exc))
    sys.exit(0 if result["status"] == "CHECK_SELECTED_BOUNDS" else 1)
