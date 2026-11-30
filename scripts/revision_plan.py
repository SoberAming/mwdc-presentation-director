"""Inventory pages in display order and validate a scoped revision plan against its source."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from pptx import Presentation


def inventory(source):
    deck = Presentation(source)
    pages = []
    for page, slide in enumerate(deck.slides, 1):
        texts = [s.text.strip() for s in slide.shapes if s.has_text_frame and s.text.strip()]
        pages.append(dict(page=page, text_excerpt=texts[:3], action="", reason="", scope=""))
    return dict(source_sha256=sha256(source.read_bytes()).hexdigest(), pages=pages, segments=[])


def validate(source, plan):
    original = inventory(source)
    if original["source_sha256"] != plan["source_sha256"]:
        raise ValueError("Revision plan belongs to a different source")
    numbers = [row["page"] for row in original["pages"]]
    if [row["page"] for row in plan["pages"]] != numbers:
        raise ValueError("List every source page exactly once in display order")
    for row in plan["pages"]:
        if row.get("action") not in ("keep", "local", "rebuild") or not all(
            isinstance(row.get(key), str) and row[key].strip() for key in ("reason", "scope")
        ):
            raise ValueError(f"Page {row['page']} needs an action, reason and permitted scope")
    for segment in plan.get("segments", []):
        pages = segment["pages"]
        if not pages or any(type(p) is not int or p not in numbers for p in pages):
            raise ValueError("Segment contains an unknown source page")
        if pages != list(range(pages[0], pages[-1] + 1)):
            raise ValueError("A segment must identify consecutive source pages")
        if not all(isinstance(segment.get(k), str) and segment[k].strip()
                   for k in ("question", "evidence", "decision")):
            raise ValueError("Segment needs an entry question, evidence and an exit decision")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--inventory", type=Path)
    mode.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.inventory:
        with args.inventory.open("x", encoding="utf-8") as stream:
            json.dump(inventory(args.source), stream, ensure_ascii=False, indent=2)
    else:
        validate(args.source, json.loads(args.check.read_text(encoding="utf-8-sig")))
        print("Source and revision plan match.")
