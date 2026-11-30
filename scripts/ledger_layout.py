"""Size two-column records in PowerPoint points using the available role faces."""
from functools import lru_cache
from pathlib import Path
import re
import sys
from unicodedata import east_asian_width

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "design-system"))
from tokens import contrast


def readable_ink(palette, background):
    return max(("ink", "white"), key=lambda name: contrast(
        "#" + palette[name].lstrip("#"), "#" + palette[background].lstrip("#")))


@lru_cache(maxsize=1)
def installed_faces():
    sys.path.insert(0, str(ROOT / "brand-engine"))
    from typography import inventory
    return inventory()


@lru_cache(maxsize=64)
def measured_face(name, size, bold):
    try:
        from PIL import ImageFont
    except ImportError:
        return None
    rows = [r for r in installed_faces() if name.casefold() in {n.casefold() for n in r["names"]}]
    rows.sort(key=lambda r: ("bold" in r["style"].lower()) != bold)
    for row in rows:
        try:
            return ImageFont.truetype(row["file"], int(round(size * 4)), index=row["index"])
        except (OSError, ValueError):
            continue
    return None


def wraps(text, width, size, faces, bold):
    count = 0
    for paragraph in text.split("\n"):
        used = 0
        count += 1
        for token in re.findall(r"[A-Za-z0-9]+|[^A-Za-z0-9]", paragraph):
            wide = east_asian_width(token[0]) in ("F", "W", "A")
            font = measured_face(faces["ea" if wide else "latin"], size, bold)
            advance = font.getlength(token) / 4 if font else len(token) * size * (1 if wide else .64)
            if token.isspace() and not used:
                continue
            if used and used + advance > width:
                count += 1
                used = 0
            used += advance
            while used > width:
                used -= width
                count += 1
    return count


def fitted_rows(items, label_w, body_w, title_size, body_size, title_faces, body_faces):
    if min(label_w, body_w) <= 1:
        raise ValueError("Ledger columns must have usable text widths")
    heights = []
    for item in items:
        left = wraps(item["title"], label_w, title_size, title_faces, True) * title_size
        right = wraps(item["body"], body_w, body_size, body_faces, False) * body_size
        heights.append(16 + 1.45 * max(left, right))
    return heights
