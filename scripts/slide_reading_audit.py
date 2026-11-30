"""Check a delivered PPTX against declared reading tasks and object requirements.

python slide_reading_audit.py --pptx deck.pptx --checks checks.json --out report.json
Exit 0 allows explicit review items; 1 means a declared requirement failed; 2 means invalid input.
Checks identify one-based pages and PowerPoint object names. A task uses pages, scope
('each' or 'group') and requires [{label, any_of:[verbatim alternatives]}]. A text
check accepts min_pt and fonts {ea:[names], latin:[names]}; table accepts rows,
columns and min_pt; chart accepts legend and integer_ticks; connector accepts avoid.
An optional top-level target_fonts list is supplied by the target environment.
"""

import argparse
from collections import Counter
import hashlib
import json
import math
from zipfile import BadZipFile
from pathlib import Path
import sys
from unicodedata import east_asian_width, normalize

from pptx import Presentation
from pptx.exc import PackageNotFoundError
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn
from pptx_audit import check_report_path, write_report, line_endpoints, pos


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strings(values):
    return (
        isinstance(values, list)
        and bool(values)
        and all(isinstance(v, str) and v.strip() for v in values)
    )


def normalized(text):
    return "".join(normalize("NFKC", text).split()).casefold()


def visible_objects(shapes, slide_size, grouped=False):
    for shape in shapes:
        properties = shape._element.xpath("./*/p:cNvPr")
        if properties and properties[0].get("hidden", "0").lower() in {"true", "1"}:
            continue
        if not grouped and shape.left is not None and shape.top is not None:
            if (
                shape.left >= slide_size[0]
                or shape.top >= slide_size[1]
                or shape.left + shape.width < 0
                or shape.top + shape.height < 0
            ):
                continue
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from visible_objects(shape.shapes, slide_size, True)
        else:
            yield shape, grouped


def visible_text(shape):
    if shape.has_text_frame:
        yield shape.text_frame.text
    elif shape.has_table:
        for cell in shape.table.iter_cells():
            if not cell.is_spanned:
                yield cell.text


def frame_runs(frame):
    for paragraph in frame.paragraphs:
        ppr = paragraph._p.find(qn("a:pPr"))
        defaults = ppr.find(qn("a:defRPr")) if ppr is not None else None
        for run in paragraph._p.xpath("./a:r|./a:fld"):
            text = "".join((t.text or "") for t in run.findall(qn("a:t")))
            if not text.strip():
                continue
            rpr = run.find(qn("a:rPr"))
            props = [x for x in (rpr, defaults) if x is not None]
            sizes = [p.get("sz") for p in props if p.get("sz")]
            faces = {}
            for script in ("latin", "ea"):
                for p in props:
                    element = p.find(qn("a:" + script))
                    if element is not None and element.get("typeface"):
                        faces[script] = element.get("typeface")
                        break
            yield text, float(sizes[0]) / 100 if sizes else None, faces


def text_properties(frame, check, inventory, context, issue):
    samples = list(frame_runs(frame))
    if not samples:
        issue("fail", "empty_text", context)
        return []
    sizes = []
    for txt, pt, faces in samples:
        if pt is not None:
            sizes.append(pt)
        if "min_pt" in check:
            if pt is None:
                issue("review", "inherited_size", context)
            elif pt < check["min_pt"]:
                issue(
                    "fail",
                    "below_min_pt",
                    {**context, "pt": pt, "required": check["min_pt"]},
                )
        for script, approved in check.get("fonts", {}).items():
            relevant = [
                ch
                for ch in txt
                if ch.isalnum()
                and (east_asian_width(ch) in {"W", "F"}) == (script == "ea")
            ]
            if not relevant:
                continue
            face = faces.get(script)
            if not face or face.startswith("+"):
                issue(
                    "review", "inherited_or_theme_face", {**context, "script": script}
                )
                continue
            if face.casefold() not in {f.casefold() for f in approved}:
                issue(
                    "fail",
                    "unexpected_explicit_face",
                    {**context, "script": script, "face": face, "accepted": approved},
                )
            if inventory is not None and face.casefold() not in inventory:
                issue(
                    "review",
                    "possible_target_font_substitution",
                    {**context, "script": script, "face": face},
                )
    return sizes


def check_table(shape, check, inventory, issue):
    if not shape.has_table:
        issue("fail", "not_native_table", {})
        return
    table = shape.table
    for attr, actual in (("rows", len(table.rows)), ("columns", len(table.columns))):
        if attr in check and check[attr] != actual:
            issue("fail", "table_dimension", {attr: actual, "required": check[attr]})
    for i, row in enumerate(table.rows):
        for j, cell in enumerate(row.cells):
            if cell.is_spanned or not cell.text.strip():
                continue
            address = {"row": i + 1, "column": j + 1}
            sizes = text_properties(cell.text_frame, check, inventory, address, issue)
            if not sizes:
                issue("review", "unknown_table_fit", address)
                continue
            width = (
                sum(
                    table.columns[col].width.pt for col in range(j, j + cell.span_width)
                )
                - cell.margin_left.pt
                - cell.margin_right.pt
            )
            height = (
                sum(table.rows[r].height.pt for r in range(i, i + cell.span_height))
                - cell.margin_top.pt
                - cell.margin_bottom.pt
            )
            size = max(sizes)
            # Approximate a projected line box; Office wrapping, defaults and auto-fit require a render.
            lines = 0
            for paragraph in cell.text.splitlines():
                estimated = sum(
                    size * (1 if east_asian_width(ch) in {"W", "F"} else 0.52)
                    for ch in paragraph
                )
                lines += max(1, math.ceil(estimated / max(1, width)))
            if min(width, height) <= 0 or max(1, lines) * size > height * 1.05:
                issue(
                    "review",
                    "possible_table_overflow",
                    {
                        **address,
                        "estimated_lines": lines,
                        "width_pt": round(width, 2),
                        "height_pt": round(height, 2),
                    },
                )


def check_chart(shape, check, issue):
    if not shape.has_chart:
        issue("fail", "not_native_chart", {})
        return
    chart = shape.chart
    if "legend" in check and chart.has_legend != check["legend"]:
        issue(
            "fail",
            "legend_presence",
            {"present": chart.has_legend, "required": check["legend"]},
        )
    if not check.get("integer_ticks"):
        return
    axes = chart._chartSpace.xpath("./c:chart/c:plotArea/c:valAx")
    if not axes:
        issue("review", "no_value_axis", {})
    for axis in axes:
        axis_id = axis.xpath("./c:axId/@val")
        ctx = {"axis_id": axis_id[0] if axis_id else None}
        if axis.xpath("./c:delete/@val") in (["1"], ["true"]):
            issue("review", "hidden_value_axis", ctx)
            continue
        if axis.xpath("./c:scaling/c:logBase"):
            issue("review", "log_scale_ticks", ctx)
            continue
        for field, path in (
            ("major_unit", "./c:majorUnit/@val"),
            ("minimum", "./c:scaling/c:min/@val"),
        ):
            values = axis.xpath(path)
            if not values:
                issue("review", "automatic_axis_" + field, ctx)
            elif not float(values[0]).is_integer():
                issue("fail", "fractional_axis_" + field, {**ctx, "value": values[0]})


def passes_interior(a, b, rect):
    # Clip the actual segment against a slightly inset rectangle. Edge contact is harmless.
    lo, hi = 0.0, 1.0
    for x, d, start, end in zip(a, (b[0] - a[0], b[1] - a[1]), rect[:2], rect[2:]):
        if start >= end:
            return False
        if abs(d) < 1e-9:
            if not start < x < end:
                return False
        else:
            t1, t2 = sorted(((start - x) / d, (end - x) / d))
            lo, hi = max(lo, t1), min(hi, t2)
            if lo >= hi:
                return False
    return hi > lo


def validate_check(check, number):
    require(isinstance(check, dict), "Expected an object for each check")
    kind = check.get("type")
    extra = {
        "task": {"pages", "scope", "requires"},
        "text": {"min_pt", "fonts"},
        "table": {"min_pt", "rows", "columns", "fonts"},
        "chart": {"legend", "integer_ticks"},
        "connector": {"avoid"},
    }
    require(kind in extra, f"Unknown check type at {number}")
    require(
        set(check)
        <= extra[kind]
        | ({"type", "id"} if kind == "task" else {"type", "id", "page", "object"}),
        f"Unknown check property at {number}",
    )
    for field in ("min_pt", "rows", "columns"):
        if field in check:
            v = check[field]
            require(
                type(v) in ((int, float) if field == "min_pt" else (int,))
                and math.isfinite(v)
                and v > 0,
                f"Invalid {field}",
            )
    if "fonts" in check:
        mapping = check["fonts"]
        require(
            isinstance(mapping, dict)
            and mapping
            and all(k in {"ea", "latin"} and strings(v) for k, v in mapping.items()),
            "Invalid fonts contract",
        )
    for field in ("legend", "integer_ticks"):
        if field in check:
            require(type(check[field]) is bool, f"{field} must be true or false")
    if kind in {"text", "chart"}:
        require(
            bool(set(check) & extra[kind]),
            f"Declare at least one {kind} requirement",
        )
    if kind == "connector":
        require(
            strings(check.get("avoid")),
            "Specify the unrelated object names to avoid",
        )
    return kind


def check_task(check, pages, content, slide_size, issue):
    groups = [pages] if check.get("scope", "each") == "group" else [[p] for p in pages]
    require(check.get("scope", "each") in {"group", "each"}, "Unknown task scope")
    requirements = check.get("requires")
    require(isinstance(requirements, list) and requirements, "Specify task evidence")
    matches = []
    for clause in requirements:
        require(
            isinstance(clause, dict)
            and set(clause) == {"label", "any_of"}
            and isinstance(clause["label"], str)
            and clause["label"].strip()
            and strings(clause["any_of"]),
            "Specify a label and literal alternatives per requirement",
        )
        for group in groups:
            found = []
            for p in group:
                if p not in content:
                    issue("fail", "page_missing_or_hidden", {"page": p})
                for sh, nested in content.get(p, []):
                    values = [normalized(t) for t in visible_text(sh)]
                    for phrase in clause["any_of"]:
                        if any(normalized(phrase) in value for value in values):
                            complete_frame = (
                                not nested
                                and not sh.rotation
                                and sh.left >= 0
                                and sh.top >= 0
                                and sh.left + sh.width <= slide_size[0]
                                and sh.top + sh.height <= slide_size[1]
                            )
                            found.append(
                                {
                                    "page": p,
                                    "object": sh.name,
                                    "literal": phrase,
                                    "frame_inside_slide": complete_frame,
                                }
                            )
            if found:
                matches.append({"label": clause["label"], "locations": found})
                if not any(m["frame_inside_slide"] for m in found):
                    issue(
                        "review",
                        "inspect_task_text_bounds",
                        {"label": clause["label"], "locations": found},
                    )
            else:
                issue(
                    "fail",
                    "required_text_missing",
                    {
                        "label": clause["label"],
                        "pages": group,
                        "alternatives": clause["any_of"],
                    },
                )
    return matches


def check_connector(sh, grouped, avoid, lookup, issue):
    if sh._element.tag != qn("p:cxnSp"):
        issue("fail", "not_native_connector", {})
    else:
        geometry = pos(sh._element)
        points = (
            line_endpoints(sh._element, *geometry) if geometry and not grouped else None
        )
        for other in avoid:
            target, nested = lookup(other)
            if target is None:
                continue
            if not any(t.strip() for t in visible_text(target)):
                issue(
                    "fail",
                    "no_foreground_text_in_avoid_object",
                    {"name": other},
                )
            elif not points or nested or target.rotation:
                issue(
                    "review",
                    "inspect_transformed_or_bent_route",
                    {"near": other},
                )
            else:
                x, y, w, h = (
                    float(v) / 914400
                    for v in (
                        target.left,
                        target.top,
                        target.width,
                        target.height,
                    )
                )
                inset = 1 / 72
                if passes_interior(
                    *points,
                    (
                        x + inset,
                        y + inset,
                        x + w - inset,
                        y + h - inset,
                    ),
                ):
                    issue(
                        "review",
                        "connector_intersects_text_frame",
                        {"near": other},
                    )


def audit(pptx, manifest):
    require(
        isinstance(manifest, dict)
        and isinstance(manifest.get("checks"), list)
        and manifest["checks"],
        "Supply a non-empty checks list",
    )
    require(set(manifest) <= {"checks", "target_fonts"}, "Unknown manifest property")
    fonts = manifest.get("target_fonts")
    require(
        fonts is None or strings(fonts),
        "target_fonts must be a non-empty list of font family names",
    )
    inventory = {f.casefold() for f in fonts} if fonts else None
    deck = Presentation(pptx)
    content = {}
    for i, slide in enumerate(deck.slides, 1):
        if slide._element.get("show", "1").lower() not in {"0", "false"}:
            content[i] = list(
                visible_objects(slide.shapes, (deck.slide_width, deck.slide_height))
            )
    results = []
    for number, check in enumerate(manifest["checks"], 1):
        kind = validate_check(check, number)
        issues = []

        def issue(level, code, details):
            item = {"level": level, "code": code, **details}
            if item not in issues:
                issues.append(item)

        pages = check.get("pages") if kind == "task" else [check.get("page")]
        require(
            isinstance(pages, list)
            and pages
            and all(type(p) is int and p > 0 for p in pages)
            and len(pages) == len(set(pages)),
            "Specify distinct positive page numbers",
        )
        record = {
            "id": check.get("id", number),
            "type": kind,
            "pages": pages,
            "issues": issues,
        }
        if kind == "task":
            record["matches"] = check_task(
                check, pages, content, (deck.slide_width, deck.slide_height), issue
            )
        else:
            page = pages[0]
            name = check.get("object")
            require(isinstance(name, str) and name.strip(), "Specify an object name")
            record["object"] = name

            def lookup(n):
                matches = [item for item in content.get(page, []) if item[0].name == n]
                if len(matches) != 1:
                    issue(
                        "fail",
                        "object_missing_or_ambiguous",
                        {"name": n, "count": len(matches)},
                    )
                    return None, False
                return matches[0]

            if page not in content:
                issue("fail", "page_missing_or_hidden", {"page": page})
            sh, grouped = lookup(name)
            if sh is not None:
                if kind == "text":
                    if sh.has_text_frame:
                        text_properties(sh.text_frame, check, inventory, {}, issue)
                    else:
                        issue("fail", "not_native_text", {})
                elif kind == "table":
                    check_table(sh, check, inventory, issue)
                elif kind == "chart":
                    check_chart(sh, check, issue)
                else:
                    check_connector(sh, grouped, check["avoid"], lookup, issue)
        record["status"] = (
            "fail"
            if any(i["level"] == "fail" for i in issues)
            else ("review" if issues else "pass")
        )
        results.append(record)
    return {
        "evidence_scope": "Native text, editable objects and explicit Open XML settings. Literal matches establish presence only. Rendering and business conclusions need independent observation.",
        "pptx_sha256": hashlib.sha256(Path(pptx).read_bytes()).hexdigest(),
        "counts": dict(Counter(row["status"] for row in results)),
        "checks": results,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("pptx", "checks", "out"):
        parser.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        check_report_path(args.out, args.pptx, args.checks)
        data = args.checks.read_bytes()
        report = audit(args.pptx, json.loads(data.decode("utf-8-sig")))
        report["checks_sha256"] = hashlib.sha256(data).hexdigest()
        write_report(args.out, json.dumps(report, ensure_ascii=False, indent=2))
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        BadZipFile,
        PackageNotFoundError,
    ) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 1 if report["counts"].get("fail") else 0


if __name__ == "__main__":
    sys.exit(main())
