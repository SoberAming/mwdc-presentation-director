"""Resolve an editable photo scrim from the cropped image and visible text areas."""
from functools import lru_cache
from PIL import Image

from artboard_cases import focus_for
from artboard_model import crop, demand, rgb, style
from artboard_overlap import approximate_lines
from visual_background_policy import luminance

DIRECTIONS = {"left": (0, False), "right": (0, True), "top": (1, False), "bottom": (1, True)}
ANGLES = {"left": 0, "right": 180, "top": 270, "bottom": 90}
LABEL = "Photo text scrim"


def validate(page):
    spec = page["scrim"]
    demand(isinstance(spec, dict), "scrim must be an object")
    demand(spec.keys() <= {"photo", "targets", "direction", "color", "strength", "protect"},
           "Unknown scrim property")
    blocks = {b["id"]: b for b in page["blocks"]}
    photo = spec.get("photo")
    demand(isinstance(photo, str) and blocks.get(photo, {}).get("kind") == "photo",
           "Scrim photo must name a picture")
    targets = spec.get("targets")
    demand(isinstance(targets, list) and targets and all(isinstance(k, str) for k in targets),
           "Scrim needs one or more text targets")
    demand(len(set(targets)) == len(targets), "Duplicate scrim target")
    order = list(blocks)
    for target in targets:
        block = blocks.get(target, {})
        demand(block.get("kind") in ("text", "node") and block.get("text", "").strip()
               and order.index(photo) < order.index(target), "Place each scrim text target after the picture")
    if "direction" in spec:
        demand(isinstance(spec["direction"], str) and spec["direction"] in DIRECTIONS, "Unknown scrim direction")
    if "color" in spec:
        rgb(spec["color"])
    if "strength" in spec:
        value = spec["strength"]
        demand(type(value) in (int, float) and 0 <= value <= 1, "Scrim strength must be between zero and one")
    protect = spec.get("protect", [])
    demand(isinstance(protect, list) and all(
        isinstance(box, list) and len(box) == 4 and all(type(x) in (int, float) and 0 <= x < float("inf") for x in box)
        and min(box[2:]) > 0 for box in protect), "Invalid protected photo rectangle")


@lru_cache(maxsize=8)
def photo_preview(path, cropbox):
    with Image.open(path) as image:
        image = image.convert("RGB")
        extent = tuple(v * d for v, d in zip(cropbox, image.size * 2))
        return image.transform((160, 96), Image.Transform.EXTENT, extent, resample=Image.Resampling.BILINEAR)


def within(box, rect):
    return all(rect[i] - .1 <= box[i] and box[i] + box[i+2] <= rect[i] + rect[i+2] + .1 for i in (0, 1))


def pixels(region, frame, image):
    us = [(region[i] - frame[i]) / frame[i+2] for i in (0, 1)]
    spans = [region[i+2] / frame[i+2] for i in (0, 1)]
    for y in range(9):
        for x in range(12):
            uv = (us[0] + spans[0] * (x + .5) / 12, us[1] + spans[1] * (y + .5) / 9)
            xy = tuple(max(0, min(d-1, int(v*d))) for d, v in zip(image.size, uv))
            yield uv, image.getpixel(xy)


def tone(rgb_bytes):
    return (luminance(rgb_bytes) + .05)


def zone(box, frame, direction):
    axis, reverse = DIRECTIONS[direction]
    a = (box[axis] - frame[axis]) / frame[axis+2]
    b = a + box[axis+2] / frame[axis+2]
    return (1-b, 1-a) if reverse else (a, b)


def fit(doc, page, areas):
    spec = page.get("scrim")
    if spec is None:
        return None
    blocks = {b["id"]: b for b in page["blocks"]}
    photo = blocks[spec["photo"]]
    frame = areas[photo["id"]]
    labels = []
    for target in spec["targets"]:
        block = blocks[target]
        face = style(doc, block)
        demand("fill" not in face, f"{target}: use transparent text over the photo")
        demand(within(areas[target], frame), f"{target}: place its text box inside the scrim photo")
        bands = list(approximate_lines(block, areas[target], face))
        demand(bands and all(within(band, frame) for band in bands), f"{target}: text falls outside the photo")
        labels.extend((band, tone(bytes.fromhex(face["ink"]))) for band in bands)

    protected = spec.get("protect", [])
    demand(all(within(box, frame) for box in protected), "Protected area must be inside the photo")
    union = [min(b[i] for b, _ in labels) for i in (0, 1)]
    union += [max(b[i] + b[i+2] for b, _ in labels) - union[i] for i in (0, 1)]
    valid = []
    for direction in (spec["direction"],) if "direction" in spec else DIRECTIONS:
        reach = max(0, zone(union, frame, direction)[1])
        limit = min((zone(b, frame, direction)[0] for b in protected), default=1)
        if limit - reach >= .09:
            valid.append((reach, direction, limit))
    demand(valid, "No room for the scrim to fade before the subject. Reframe or use separate photo and text areas.")
    reach, direction, limit = min(valid)
    end = min(limit, reach + .25)
    axis, reverse = DIRECTIONS[direction]
    with Image.open(photo["_path"]) as image:
        ratio = image.width / image.height
    frame_ratio = frame[2] / frame[3]
    l, t, r, b = crop(ratio, frame_ratio, focus_for(photo, ratio, frame_ratio))
    image = photo_preview(photo["_path"], (l, t, 1-r, 1-b))
    samples = []
    for box, ink in labels:
        for uv, pixel in pixels(box, frame, image):
            point = 1 - uv[axis] if reverse else uv[axis]
            weight = max(0, min(1, (end - point) / (end - reach)))
            samples.append((ink, pixel, weight))

    def contrast(color, opacity):
        scores = []
        for ink, pixel, weight in samples:
            alpha = weight * opacity
            blended = tone(tuple(round(a + (b-a)*alpha) for a, b in zip(pixel, color)))
            scores.append(max(blended, ink) / min(blended, ink))
        scores.sort()
        return scores[int(len(scores) * .05)]

    dark = tuple(round(v * .16) for v in image.getpixel((80, 48)))
    light = tuple(round(255 - (255-v)*.13) for v in image.getpixel((80, 48)))
    colors = [bytes.fromhex(spec["color"])] if "color" in spec else [dark, light]
    steps = [spec["strength"]] if "strength" in spec else [i / 20 for i in range(19)]
    for opacity in steps:
        score, color = max((contrast(color, opacity), color) for color in colors)
        if score >= 4.5:
            break
    return {"photo": photo["id"], "targets":spec["targets"], "direction":direction,
            "color":bytes(color).hex().upper(), "strength":opacity,
            "hold":int(round(reach*100000)), "fade_end":int(round(end*100000)),
            "before_estimate":round(contrast(color, 0), 2), "after_estimate":round(score, 2),
            "review":score < 4.5}
