"""Resolve editable page colors, installed text faces and a reproducible background."""
import base64
import hashlib
from functools import lru_cache
from io import BytesIO
import json
import math

from PIL import ImageStat
import visual_spec_art as art
from artboard_model import demand, rgb
from ledger_layout import installed_faces
from visual_background_policy import luminance


def mix(a, b, ratio):
    return bytes(round(x + (y - x) * ratio) for x, y in zip(bytes.fromhex(a), bytes.fromhex(b))).hex().upper()


def contrast(a, b):
    lo, hi = sorted(luminance(bytes.fromhex(c)) for c in (a, b))
    return (hi + .05) / (lo + .05)


def readable(color, *grounds):
    def minimum_contrast(value):
        return min(contrast(value, ground) for ground in grounds)

    if minimum_contrast(color) >= 4.5:
        return color
    end = max(("FFFFFF", "101010"), key=minimum_contrast)
    for step in range(1, 21):
        value = mix(color, end, step / 20)
        if minimum_contrast(value) >= 4.5:
            return value
    return end


def palette(brand, ground):
    brand, ground = rgb(brand).upper(), rgb(ground).upper()
    dark = luminance(bytes.fromhex(ground)) < .22
    ink = readable(mix(brand, "FFFFFF" if dark else "111111", .87), ground)
    return {"paper": ground, "ink": ink, "muted": readable(mix(ground, ink, .67), ground),
            "accent": readable(brand, ground), "brand": brand, "stroke": mix(ground, ink, .27),
            "stripe": mix(ground, brand, .17), "light": mix(ground, brand, .31)}


def token(value, colors):
    if isinstance(value, str) and value.startswith("$"):
        demand(value[1:] in colors, f"Unknown color role {value}")
        return colors[value[1:]]
    return rgb(value).upper()


def role_style(doc, block, colors):
    # Page-specific token resolution also handles locally authored literal colors.
    base = {**doc.get("roles", {}).get(block.get("role"), {}), **block.get("style", {})}
    for key in ("ink", "fill", "stroke", "accent", "muted", "stripe"):
        if key in base:
            base[key] = token(base[key], colors)
    return base


def source_tint(block):
    from PIL import Image
    with Image.open(block["_path"]) as im:
        thumb = im.convert("RGB")
        thumb.thumbnail((80, 80))
        # Near-neutral median keeps highly saturated photographs from coloring the entire deck.
        return bytes(int(x) for x in ImageStat.Stat(thumb).median).hex().upper()


def reading_field(page, canvas):
    """Find the dominant text column, excluding full-width headings and footers."""
    w, h = canvas
    boxes = []
    for areas in page.get("layouts", {}).values():
        for b in page["blocks"]:
            if b["kind"] not in ("text", "node") or b["id"] not in areas:
                continue
            x, y, bw, bh = areas[b["id"]]
            if y < .85 * h and bw < .82 * w and bh > .035 * h:
                boxes.append((x/w, y/h, bw/w, bh/h))
    if not boxes:
        return [.04, .10, .63, .72]
    left, right = ([b for b in boxes if (b[0]+b[2]/2 < .5) == side] for side in (True, False))
    main = max((left,right),key=lambda group: sum(b[2]*b[3] for b in group))
    x = max(0, min(b[0] for b in main) - .02)
    y = max(0, min(b[1] for b in main) - .03)
    x2 = min(1, max(b[0]+b[2] for b in main) + .02)
    y2 = min(1, max(b[1]+b[3] for b in main) + .03)
    return [x, y, x2-x, y2-y]


def prepare(doc):
    design = doc.get("visual_design")
    if design is None and not doc.get("request") and not any("surface" in p or "_design_decision" in p for p in doc["pages"]):
        return
    design = design or {}
    demand(isinstance(design, dict), "visual_design must be an object")
    photos = [b for p in doc["pages"] for b in p["blocks"] if b["kind"] == "photo"]
    brand = design.get("brand_color")
    if brand is None:
        brand = source_tint(photos[0]) if photos else "436568"
    direction = design.get("type_direction", "neutral")
    demand(direction in ("neutral", "editorial", "technical"), "Unknown type_direction")
    texts = []
    for p in doc["pages"]:
        surface = p.get("surface", {})
        demand(isinstance(surface, dict), "surface must be an object")
        explicit = p.get("background")
        ground = rgb(surface.get("color", explicit or design.get("paper", mix("FAFAF8", brand, .035)))).upper()
        colors = palette(brand, ground)
        overrides = design.get("colors", {})
        demand(isinstance(overrides, dict) and not set(overrides)-colors.keys(), "Unknown palette role")
        colors.update({k: rgb(v).upper() for k, v in overrides.items()})
        colors["paper"] = ground
        specs = p["blocks"]
        controls = {"quiet", "strength", "focal", "kind", "color", "light", "angle", "reason"}
        demand(not set(surface) - controls, "Unknown surface property")
        busy = any(b["kind"] in ("table", "chart") for b in specs)
        decision = p.get("_design_decision")
        kind = surface.get("kind", "auto")
        if kind == "auto":
            if "background_end" in p:
                kind = "gradient"
            elif decision and not p.get("frame_locked"):
                kind = "soft-light" if decision["page_task"] == "open-layout" else "flat"
            elif busy or explicit or p.get("frame_locked"):
                kind = "flat"
            else:
                kind = "soft-light"
        demand(kind in {"flat", "gradient"} | art.MATERIAL_RECIPES, "Unknown surface kind")
        quiet = art.unit_box(surface.get("quiet", reading_field(p,doc["canvas"])), "surface quiet")
        focal = surface.get("focal", [.85 if quiet[0] + quiet[2]/2 <= .5 else .15, .34])
        demand(isinstance(focal, list) and len(focal) == 2, "surface focal needs two coordinates")
        focal = [art.fraction(v, "surface focal") for v in focal]
        strength = art.fraction(surface.get("strength", .58 if decision else .70), "surface strength")
        angle = surface.get("angle", 0)
        demand(isinstance(angle, (int, float)) and math.isfinite(angle), "Invalid surface angle")
        light = token(surface.get("light", p.get("background_end", "$light")), colors)
        if decision and not p.get("frame_locked") and kind == "soft-light":
            peak = mix(ground, light, strength)
            adjusted = {}
            for key in ("ink", "muted", "accent"):
                if key not in overrides:
                    old = colors[key]
                    colors[key] = readable(old, ground, peak)
                    if colors[key] != old:
                        adjusted[key] = {"before":old, "after":colors[key]}
            if adjusted:
                decision["text_colors_adjusted"] = adjusted
        for b in specs:
            styles = role_style(doc, b, colors)
            styles.setdefault("ink", colors["ink"])
            if b["kind"] in ("chart", "table"):
                for key in ("accent", "muted", "stroke", "stripe"):
                    styles.setdefault(key, colors[key])
                styles.setdefault("fill", ground)
                styles.setdefault("on_accent", max(("FFFFFF","151515"), key=lambda c: contrast(c, styles["accent"])))
            b["style"] = styles
            if b["kind"] in ("text", "node", "table", "chart"):
                texts.append(b)
        p["_surface"] = dict(kind=kind, color=ground, light=light, quiet=list(quiet), focal=focal,
                             strength=strength, angle=angle % 360)
        p["_palette"] = colors
        if decision:
            decision.setdefault("surface", "authored" if surface.get("kind", "auto") != "auto" else "automatic")
            if surface.get("reason"):
                decision["surface_reason"] = surface["reason"]
        p["background"] = ground
        if kind == "gradient":
            p["background_end"] = light
        else:
            p.pop("background_end", None)
    resolve_fonts(texts, direction)


def resolve_fonts(blocks, direction):
    from collections import defaultdict
    from plan_visual_fonts import typography
    profile = typography.CAT["profiles"][{"neutral":"enterprise-tech","editorial":"editorial-book",
                                         "technical":"industrial"}[direction]]
    groups = defaultdict(list)
    for b in blocks:
        role = b.get("role", b["id"]).lower()
        usage = "title" if role in ("head","title","hero","headline","display") else "body"
        groups[(usage, bool(b["style"].get("bold")), role in ("number","metric","data"))].append(b)
    for (usage, bold, numeric), parts in groups.items():
        def sample(b):
            if b["kind"] == "table":
                return " ".join(str(v) for row in b["rows"] for v in row)
            if b["kind"] == "chart":
                return " ".join(map(str, [b["label"], *b["categories"], *b["values"]]))
            return b["text"]
        content = " ".join(sample(b) for b in parts)
        for script, field in (("cjk", "font"), ("latin", "font_latin")):
            missing = [b for b in parts if field not in b["style"]]
            points = typography.chars(content, script)
            if not missing or not points:
                continue
            candidates = profile.get("roles", {}).get("number", {}).get(script) if numeric else None
            candidates = candidates or profile[f"{script}_{usage}"]
            # Include installed system faces after the direction-specific catalog candidates.
            selected = typography.choose(candidates, installed_faces(), points, 700 if bold else 400)
            if not selected.get("family"):
                system = (["SimSun", "Microsoft YaHei", "DengXian"] if direction == "editorial" and usage == "title"
                          else ["Microsoft YaHei", "DengXian", "SimSun"]) if script == "cjk" else (
                              ["Georgia", "Cambria", "Arial"] if usage == "title" and direction == "editorial"
                              else ["Consolas", "Arial"] if numeric else ["Arial", "Calibri"])
                selected = typography.choose([], installed_faces(), points, 700 if bold else 400, preferred=system)
            for b in missing:
                if selected.get("family"):
                    b["style"][field] = selected["family"]
                b.setdefault("_font_selection", {})[script] = {
                    "status":selected["status"], "family":selected.get("family"), "weight":selected.get("actual_weight")}


@lru_cache(maxsize=12)
def material_bytes(settings, size):
    s = json.loads(settings)
    config = dict(s, recipe=s["kind"], color="base", light="light")
    image = art.material_image(config, {"base": s["color"], "light": s["light"]}, size)
    stream = BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def background(p, canvas):
    s = p.get("_surface")
    if not s or s["kind"] in ("gradient", "flat"):
        return None
    try:
        size = art.image_size(canvas)
        return material_bytes(json.dumps(s, sort_keys=True), size)
    except (OSError, RuntimeError, ValueError, AttributeError) as error:
        # Both writers consult this resolved decision, including its fallback reason.
        s.update(kind="gradient", fallback=type(error).__name__)
        p["background_end"] = s["light"]
        return None


def web_surface(p, canvas):
    pixels = background(p, canvas)
    base = "#" + p.get("background", "FFFFFF")
    if pixels:
        return f"{base} url(data:image/png;base64,{base64.b64encode(pixels).decode()}) center/100% 100% no-repeat"
    if "background_end" in p:
        angle = p.get("_surface", {}).get("angle", 0)
        return f"linear-gradient({(90 - angle) % 360}deg,{base},#{p['background_end']})"
    return base


def appearance_receipt(doc):
    result = {}
    for p in doc["pages"]:
        if "_surface" not in p:
            continue
        pixels = background(p, doc["canvas"])
        result[p["id"]] = {"surface": p["_surface"], "palette": p["_palette"],
                           "background_sha256": hashlib.sha256(pixels).hexdigest() if pixels else None,
                           "fonts": {b["id"]: {**{k:v for k,v in b["style"].items() if k in ("font","font_latin")},
                                               "selection": b.get("_font_selection", {})}
                                     for b in p["blocks"] if b["kind"] in ("text","table","node","chart")}}
        if "_design_decision" in p:
            result[p["id"]]["design_decision"] = p["_design_decision"]
    return result
