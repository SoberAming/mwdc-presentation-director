"""Put PowerPoint-authored timing into the original package without rewriting its art."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile

from lxml import etree as ET
from notes import allocate_notes
from stage_io import NS, add_notes, dump, layers, presentation, relations, replace_parts, tag


def unique_names(root):
    by_name = {}
    for shape_id, shape in layers(root).items():
        # First is the group's own nonvisual property, before child shapes.
        name = next(shape.iter(tag("p", "cNvPr"))).get("name")
        by_name.setdefault(name, []).append(shape_id)
    return by_name


def transplant(original, authored, page):
    if original.find("p:timing", NS) is not None:
        raise ValueError(f"slide {page['page']} already has a timing tree")
    timing = authored.find("p:timing", NS)
    if timing is None:
        raise ValueError("PowerPoint returned no animation tree")
    original_names = unique_names(original)
    authored_names = unique_names(authored)
    ids = {}
    for beat in page["beats"]:
        for effect in beat["effects"]:
            name = effect["target"]
            old = original_names.get(name, [])
            new = authored_names.get(name, [])
            if len(old) != 1 or len(new) != 1:
                raise ValueError(f"ambiguous or missing shape {name!r}")
            ids[str(new[0])] = str(old[0])
    for node in timing.iter():
        if any(key.startswith("{" + NS["r"] + "}") for key in node.attrib):
            raise ValueError("animation depends on an external package relationship")
        if "spid" in node.attrib:
            node.set("spid", ids[node.get("spid")])
    ext = original.find("p:extLst", NS)
    if ext is None:
        original.append(timing)
    else:
        original.insert(original.index(ext), timing)


def merge(source, rendered, plan, destination):
    changes = {}
    with ZipFile(source) as src, ZipFile(rendered) as ppt:
        original_order, original_size = presentation(src)
        output_order, output_size = presentation(ppt)
        if len(original_order) != len(output_order) or original_size != output_size:
            raise ValueError("PowerPoint changed slide count or dimensions")
        has_notes_master = any(name.startswith("ppt/notesMasters/notesMaster") and name.endswith(".xml") for name in src.namelist())
        for page in plan["slides"]:
            index = page["page"] - 1
            src_part = original_order[index]
            original = ET.fromstring(src.read(src_part))
            authored = ET.fromstring(ppt.read(output_order[index]))
            transplant(original, authored, page)
            changes[src_part] = dump(original)
            notes = [part for part in relations(src, src_part).values() if part.startswith("ppt/notesSlides/")]
            if len(notes) == 1:
                part = notes[0]
                body = ET.fromstring(src.read(part))
            elif not notes and has_notes_master:
                part, body = allocate_notes(src, changes, src_part)
            elif not notes:
                print(f"Slide {index + 1}: no notes master; presenter cues are in the supplied plan.")
                continue
            else:
                raise ValueError("ambiguous notes part")
            add_notes(body, [f"点击 {number}　{beat['cue']}" for number, beat in enumerate(page["beats"], 1)])
            changes[part] = dump(body)
    replace_parts(source, destination, changes)


if __name__ == "__main__":
    source, rendered, plan_file, destination = map(Path, sys.argv[1:])
    merge(source, rendered, json.loads(plan_file.read_text(encoding="utf-8-sig")), destination)
