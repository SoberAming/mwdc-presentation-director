"""Recommend a library pair before layout and apply verifiable, material-backed changes."""

from PIL import Image
from artboard_model import crop, demand, style
from reference_cases import rank


def record_change(log, target, prop, before, after, layout=None):
    if before != after:
        item = {"object": target, "property": prop, "before": before, "after": after}
        if layout is not None:
            item["layout"] = layout
        log.append(item)


def focus_for(block, source_ratio, frame_ratio):
    """Convert an observed source point to object-position for this frame."""
    if "_subject" not in block:
        return block.get("focus", [0.5, 0.5])
    remaining = [min(1, frame_ratio / source_ratio), min(1, source_ratio / frame_ratio)]
    return [
        max(0, min(1, (point - span / 2) / (1 - span))) if span < 1 else 0.5
        for point, span in zip(block["_subject"], remaining)
    ]


def plan(doc, page, *, task_match=True):
    if (
        doc.get("reference_guidance") == "off"
        or page.get("reference_guidance") == "off"
        or page.get("frame_locked")
    ):
        return {"status": "disabled", "changes": []}
    blocks = page["blocks"]
    photos = [b for b in blocks if b["kind"] == "photo"]
    tables = [b for b in blocks if b["kind"] == "table"]
    texts = [b for b in blocks if b["kind"] == "text"]
    prose = [
        b
        for b in texts
        if b["id"] != "title"
        and b.get("role") not in ("title", "head", "headline", "caption", "label", "folio")
        and not b.get("caption_for")
        and (len(b["text"].strip()) >= 30 or "\n" in b["text"].strip())
    ]
    by_id = {b["id"]: b for b in blocks}
    captions = [b for b in texts if b.get("caption_for")]
    for b in captions:
        demand(
            by_id.get(b["caption_for"], {}).get("kind") == "photo",
            f"{page['id']}/{b['id']}: caption_for must name a photo",
        )
    matched_pairs = {}
    for b in photos:
        matched_pairs.setdefault(b["_path"], []).append(b)
    pairs = [group for group in matched_pairs.values() if len(group) == 2]
    available = {
        "detail": bool(photos),
        "callout": bool(photos and captions),
        "compare": bool(pairs),
        "record": bool(tables or len(prose) >= 2),
        "exception": bool(tables or any(b["kind"] == "chart" for b in blocks)),
        "pause": page.get("page_role", page["id"]) in ("cover", "chapter"),
    }
    title = " ".join(
        b["text"] for b in texts if b["id"] == "title" or b.get("role") in ("title", "head", "headline")
    )
    contents = " ".join(
        str(b.get("text", b.get("alt", ""))) + " " + " ".join(map(str, b.get("rows", [[]])[0]))
        for b in blocks
    )
    fields = [
        str(v).casefold() for v in (page.get("reading_task", ""), title, contents, doc.get("request", ""))
    ]
    pick = rank(fields, available, task_match=task_match)
    if not pick:
        return {"status": "no-match", "changes": []}
    changes = []
    target_groups = {
        "detail": photos,
        "callout": captions,
        "compare": [b for group in pairs for b in group],
        "record": tables + prose,
        "exception": tables + [b for b in blocks if b["kind"] == "chart"],
        "pause": [
            b for b in texts if b["id"] == "title" or b.get("role") in ("head", "title", "headline")
        ],
    }
    details = {
        **pick,
        "status": "guidance",
        "targets": [b["id"] for b in target_groups[pick["operation"]]],
        "changes": changes,
    }
    layouts = page.get("layouts", {})
    action = pick["operation"]
    if action == "detail":
        for b in photos:
            if "subject_point" not in b or "focus" in b:
                continue
            point = b["subject_point"]
            demand(
                len(point) == 2 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in point),
                "Invalid observed photo subject_point",
            )
            b["_subject"] = point
            with Image.open(b["_path"]) as im:
                ratio = im.width / im.height
            for name, areas in layouts.items():
                _, _, w, h = areas[b["id"]]
                frame = w / h
                record_change(
                    changes,
                    b["id"],
                    "crop",
                    crop(ratio, frame, [0.5, 0.5]),
                    crop(ratio, frame, focus_for(b, ratio, frame)),
                    name,
                )
    elif action == "compare":
        for name, areas in layouts.items():
            for group in pairs:
                a, b = (s["id"] for s in group)
                width = min(areas[a][2], areas[b][2])
                height = min(areas[a][3], areas[b][3])
                for key in (a, b):
                    x, y, w, h = areas[key]
                    after = [x + (w - width) / 2, y + (h - height) / 2, width, height]
                    record_change(changes, key, "bounds", areas[key], after, name)
                    areas[key] = after
    elif action == "callout":
        for name, areas in layouts.items():
            for b in captions:
                key = b["id"]
                pic = areas[b["caption_for"]]
                x, y, w, h = areas[key]
                if y >= pic[1] + pic[3] - 1:
                    after = [pic[0], y, min(w, pic[2]), h]
                    record_change(changes, key, "bounds", areas[key], after, name)
                    areas[key] = after
    elif action == "record":
        for b in tables:
            if "prose_columns" in b:
                continue
            cols = [
                i for i in range(len(b["widths"])) if any(len(str(row[i])) >= 30 for row in b["rows"][1:])
            ]
            if cols:
                b["prose_columns"] = cols
                record_change(changes, b["id"], "prose_columns", [], cols)
        for b in prose:
            role = doc.get("roles", {}).get(b.get("role"), {})
            if "valign" not in role and "valign" not in b.get("style", {}) and not b.get("fit_height"):
                previous = style(doc, b)["valign"]
                b.setdefault("style", {})["valign"] = "top"
                record_change(changes, b["id"], "valign", previous, "top")
    elif action == "exception":
        for b in tables:
            if "evidence_row" in b and "highlight_rows" not in b:
                row = b["evidence_row"]
                demand(
                    type(row) is int and 0 < row < len(b["rows"]),
                    "evidence_row must name a source data row",
                )
                b["highlight_rows"] = [row]
                record_change(changes, b["id"], "highlight_rows", [], [row])
    if changes:
        details["status"] = "applied"
    return details
