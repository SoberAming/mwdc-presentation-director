#!/usr/bin/env python3
"""Check declared diagram relationships, atlas references and native PPTX object names."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import posixpath
import re
import sys
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile


if Path(__file__).with_name("pptx_audit.py").is_file():
    from pptx_audit import NS, parse
else:
    NS = {
        "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    }

    def parse(package, member):
        return ET.fromstring(package.read(member))


RELATION_FAMILIES = {
    "hierarchy": ("F01", "F14"),
    "ecosystem": ("F02", "F03", "F20", "F21"),
    "responsibility": ("F04", "F16", "F18"),
    "evidence": ("F05", "F22"),
    "governance": ("F06", "F11"),
    "feedback": ("F07", "F17"),
    "conversion": ("F08", "F09"),
    "mapping": ("F10", "F19"),
    "system": ("F01", "F02", "F03", "F06", "F11", "F21"),
    "sequence": ("F12", "F13", "F18"),
    "matrix": ("F15",),
    "decision": ("F17",),
    "journey": ("F09", "F18"),
    "handoff": ("F16", "F20"),
    "interaction": ("F02", "F20"),
    "comparison": ("F15", "F22"),
}
EMPTY_REASONS = {
    "-", "–", "—", "?", "n/a", "na", "none", "todo", "tbd", "placeholder", "plain", "original",
    "待补", "待定", "略", "无", "暂无", "原因", "理由", "原创", "不适用", "无匹配",
    "没有合适样本", "无合适样本", "无合适参考", "不画图",
}
CHART_NAMES = {
    "{http://schemas.openxmlformats.org/drawingml/2006/chart}chart",
    "{http://schemas.microsoft.com/office/drawing/2014/chartex}chart",
}
REVIEW_BOUNDARY = (
    "Checks the declared plan, atlas-family association, and named native drawing objects. "
    "Review relation coverage, reasons, visual semantics, arrow endpoints, and rendered reading order separately."
)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def specific_reason(value):
    if not nonempty(value):
        return False
    word = value.strip().rstrip(".。!！?？").strip().casefold()
    return bool(word) and word not in EMPTY_REASONS


def default_atlas():
    entry = Path(__file__).resolve()
    roots = [
        entry.parents[1],
        Path.home() / ".codex" / "skills" / "mwdc-presentation-director",
        Path.home() / ".agents" / "skills" / "mwdc-presentation-director",
    ]
    for root in roots:
        atlas = root / "references" / "visual-atlas"
        if any(atlas.glob("*-catalog.json")):
            return atlas
    raise ValueError("installed visual-atlas catalogs could not be found")


def atlas_references(atlas):
    catalogs = [json.loads(f.read_text(encoding="utf-8-sig")) for f in sorted(atlas.glob("*-catalog.json"))]
    if not catalogs:
        raise ValueError("no visual-atlas catalogs were found")
    references = defaultdict(set)
    by_page = defaultdict(list)
    for catalog in catalogs:
        for entry in catalog["entries"]:
            code = entry["id"]
            if "batch" in catalog and "page" in entry:
                by_page[catalog["batch"], entry["page"]].append(code)
            for value in (entry.get("family"), entry.get("families")):
                if isinstance(value, str):
                    references[code].add(value)
                elif isinstance(value, list):
                    references[code].update(value)
            references.setdefault(code, set())

    # A project may supply its historical schema; installed cases use direct family IDs.
    for catalog in catalogs:
        for family in catalog.get("families", []):
            members = [(family.get("origin", catalog["batch"]), family.get("source_pages", []))]
            members.extend(
                (key.split("_", 1)[0], pages)
                for key, pages in family.items()
                if re.fullmatch(r"B[0-9]+_pages", key)
            )
            for batch, pages in members:
                for page in pages:
                    for reference in by_page[batch, page]:
                        references[reference].add(family["id"])
    return references


def slide_parts(package):
    present = "ppt/presentation.xml"
    root = parse(package, present)
    rels = parse(package, "ppt/_rels/presentation.xml.rels")
    rels_by_id = {}
    for rel in rels:
        if rel.get("Type", "").rsplit("/", 1)[-1] != "slide" or rel.get("TargetMode") == "External":
            continue
        rel_id = rel.get("Id")
        if rel_id in rels_by_id:
            raise ValueError("duplicate slide relationship id")
        target = rel.get("Target", "")
        rels_by_id[rel_id] = posixpath.normpath(
            target.lstrip("/") if target.startswith("/") else posixpath.join("ppt", target)
        )

    members = package.namelist()
    available = set(members)
    if len(available) != len(members):
        raise ValueError("duplicate ZIP members")
    relationship_id = "{" + NS["r"] + "}id"
    parts = []
    for slide in root.findall("p:sldIdLst/p:sldId", NS):
        part = rels_by_id.get(slide.get(relationship_id))
        if part is None or part not in available:
            raise ValueError(f"missing slide relationship or slide part at position {len(parts) + 1}")
        parts.append(part)
    if not parts:
        raise ValueError("no slides found in PowerPoint presentation order")
    return parts


def native_kind(shape):
    prefix = "{" + NS["p"] + "}"
    if shape.tag in {prefix + "sp", prefix + "cxnSp"}:
        return "connector" if shape.tag == prefix + "cxnSp" else "text_or_shape"
    if shape.tag == prefix + "graphicFrame":
        data = shape.find("a:graphic/a:graphicData", NS)
        if data is not None:
            if data.find("a:tbl", NS) is not None:
                return "table"
            if any(child.tag in CHART_NAMES for child in data):
                return "chart"
    return None


def collect_names(tree, names, hidden_ancestor=False):
    group_tag = "{" + NS["p"] + "}grpSp"
    for shape in tree:
        # An immediate non-visual property identifies the object itself, even in a group.
        props = shape.find("./*/p:cNvPr", NS)
        hidden = hidden_ancestor or (
            props is not None and props.get("hidden", "").casefold() in {"1", "true"}
        )
        if props is not None and nonempty(props.get("name")):
            names[props.get("name")].append("hidden" if hidden else native_kind(shape))
        if shape.tag == group_tag:
            collect_names(shape, names, hidden)


def slide_names(package, part):
    tree = parse(package, part).find("p:cSld/p:spTree", NS)
    if tree is None:
        raise ValueError("slide part lacks its own shape tree")
    names = defaultdict(list)
    collect_names(tree, names)
    return names


def check_objects(entry, package, part, by_part):
    wanted = entry.get("objects")
    if not isinstance(wanted, list) or not all(nonempty(item) for item in wanted):
        return 0, ["objects must be an array of nonempty exact object names"]
    if len(wanted) < 2 or len(set(wanted)) != len(wanted):
        return 0, ["objects must contain at least two distinct names and no repeats"]

    if part not in by_part:
        by_part[part] = slide_names(package, part)
    names = by_part[part]
    issues = []
    for label in wanted:
        matches = names.get(label, [])
        if not matches:
            issues.append(f"object {label!r} not found in the slide's native drawing or group children")
        elif len(matches) != 1:
            issues.append(f"object {label!r} is ambiguous on this slide")
        elif matches[0] in {None, "hidden"}:
            issues.append(f"object {label!r} is not a visible native text, shape, connector, table, or chart")
    return len(wanted) - len(issues), issues


def audit_entries(package, parts, entries, atlas, report):
    references = None
    names_by_part = {}
    for index, entry in enumerate(entries, start=1):
        context = f"slides[{index}]"
        if not isinstance(entry, dict):
            report["errors"].append(f"{context}: expected an object")
            continue
        slide = entry.get("slide")
        known = type(slide) is int and 1 <= slide <= len(parts)
        issues = [] if known else [f"slide must be an integer from 1 to {len(parts)}"]
        if known:
            context += f" (slide {slide})"

        mode = entry.get("mode")
        relation = entry.get("relation")
        allowed = RELATION_FAMILIES.get(relation) if isinstance(relation, str) else None
        family = entry.get("family")
        family_ok = allowed is not None and family in allowed
        if not allowed:
            issues.append("relation must be a supported stable relation")
        elif (mode == "native" or "family" in entry) and not family_ok:
            issues.append(f"family {family!r} cannot be used for {relation}; expected {' or '.join(allowed)}")
        for key in ("source", "question"):
            if not nonempty(entry.get(key)):
                issues.append(f"{key} must be nonempty text")

        if mode == "plain":
            if not specific_reason(entry.get("reason")):
                issues.append("plain mode requires a specific reason")
        elif mode == "native":
            reference = entry.get("reference")
            if reference == "original":
                if not specific_reason(entry.get("reason")):
                    issues.append("original reference requires a specific reason that no catalog sample fits")
            elif not nonempty(reference):
                issues.append("reference must name a catalog sample or original")
            elif family_ok:
                if references is None:
                    references = atlas_references(atlas if atlas is not None else default_atlas())
                if reference not in references:
                    issues.append(f"unknown atlas reference {reference!r}")
                elif family not in references[reference]:
                    issues.append(f"atlas reference {reference!r} is not associated with {family}")
            if known:
                checked, object_issues = check_objects(entry, package, parts[slide - 1], names_by_part)
                report["native_objects_checked"] += checked
                issues.extend(object_issues)
        else:
            issues.append("mode must be native or plain")
        report["errors"].extend(f"{context}: {error}" for error in issues)


def audit(pptx, plan, *, atlas_dir=None):
    pptx = Path(pptx)
    plan = Path(plan)
    atlas = Path(atlas_dir) if atlas_dir is not None else None
    report = {
        "file": str(pptx), "plan": str(plan), "deck_sha256": None, "plan_sha256": None,
        "slides_in_deck": 0, "plan_entries": 0, "native_objects_checked": 0,
        "review_boundary": REVIEW_BOUNDARY, "errors": [],
    }
    try:
        plan_bytes = plan.read_bytes()
        report["plan_sha256"] = hashlib.sha256(plan_bytes).hexdigest()
        with pptx.open("rb") as source:
            digest = hashlib.sha256()
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
            report["deck_sha256"] = digest.hexdigest()
            declared = json.loads(plan_bytes)
            if not isinstance(declared, dict) or not isinstance(declared.get("slides"), list):
                raise ValueError("plan must be an object with a slides array")
            entries = declared["slides"]
            report["plan_entries"] = len(entries)
            with ZipFile(source) as package:
                parts = slide_parts(package)
                report["slides_in_deck"] = len(parts)
                audit_entries(package, parts, entries, atlas, report)
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError, BadZipFile) as error:
        report["errors"].append(str(error))
    report["status"] = "FAIL" if report["errors"] else "PASS_PLAN_AND_OBJECTS_ONLY"
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pptx", type=Path)
    cli.add_argument("--plan", type=Path, required=True)
    cli.add_argument("--atlas-dir", type=Path, help="Read a project-supplied catalog directory")
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.out is not None and args.out.resolve() in {args.pptx.resolve(), args.plan.resolve()}:
        cli.error("--out must be different from the PowerPoint and plan files")

    report = audit(args.pptx, args.plan, atlas_dir=args.atlas_dir)
    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output + "\n", encoding="utf-8")
    print(output)
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
