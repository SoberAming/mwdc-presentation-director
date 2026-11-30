"""Trial, build or independently read back an editable-artboards/1 project."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import tempfile
from artboard_model import asset_hashes, demand, geometry, layout_name, load, needs_browser, sha
from artboard_web import BrowserUnavailable, browser_session, html, measure
from artboard_native import audit, build
from artboard_cases import plan
from artboard_appearance import appearance_receipt
from artboard_scrim import fit as fit_scrim


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def page_hash(doc, p):
    blocks = [
        {
            **{k: v for k, v in b.items() if k != "_path"},
            **({"image_sha": sha(b["_path"])} if b["kind"] == "photo" else {}),
        }
        for b in p["blocks"]
    ]
    obj = {
        "canvas": doc["canvas"],
        "roles": doc.get("roles", {}),
        "lang": doc.get("lang", "zh-CN"),
        "page": {k: v for k, v in p.items() if k not in ("blocks", "choice", "reason")},
        "blocks": blocks,
    }
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def capture(client, doc, p, name, folder):
    path = folder / f"{p['id']}--{name}.html"
    path.write_text(html(doc, p, name), encoding="utf-8")
    boxes = measure(client, doc, path, p, name)
    for key, (_, _, _, h) in p["layouts"][name].items():
        demand(boxes[key][3] <= h + 1, f"{p['id']}/{key} exceeds reserved text height")
    return boxes


def run(args, folder):
    receipt = (
        json.loads((folder / "receipt.json").read_text(encoding="utf-8"))
        if args.action == "verify"
        else None
    )
    current = receipt is None or receipt.get("artboard_revision", 0) >= 3
    new = receipt is None or receipt.get("artboard_revision", 0) >= 4
    doc = load(args.artboards, planning=args.action == "plan-cases", enable_appearance=current, enable_creation=new)
    appearance = appearance_receipt(doc)
    legacy = (
        receipt is not None and "artboard_revision" not in receipt and "reference_cases" not in receipt
    )
    picks = {} if legacy else {p["id"]: plan(doc, p, task_match=current) for p in doc["pages"]}
    if args.action == "plan-cases":
        write(folder / "reference-plan.json", picks)
        return
    if args.action == "trial":
        p = next((p for p in doc["pages"] if p["id"] == args.page), None)
        demand(p is not None, "Unknown --page")
        demand(
            len(p["layouts"]) >= 2
            and len({json.dumps(v, sort_keys=True) for v in p["layouts"].values()}) >= 2,
            "Trial needs two distinct compositions",
        )
        with browser_session() as client:
            result = {n: capture(client, doc, p, n, folder) for n in p["layouts"]}
        write(
            folder / "trial.json",
            {
                "page": p["id"],
                "design_sha256": page_hash(doc, p),
                "measured": result,
                "reference": picks[p["id"]],
            },
        )
        return
    if args.action == "verify":
        if not legacy:
            demand(
                receipt.get("artboard_revision") in (2, 3, 4)
                and receipt.get("reference_cases") == json.loads(json.dumps(picks)),
                "Referenced cases or object changes differ",
            )
            if current:
                demand(receipt.get("appearance") == appearance, "Resolved background, color or type differs")
        demand(
            receipt["source_sha256"] == sha(args.artboards)
            and receipt["assets"] == asset_hashes(doc)
            and receipt["pptx_sha256"] == sha(folder / "final.pptx"),
            "Evidence or inputs changed",
        )
        for p in doc["pages"]:
            name = layout_name(p)
            actual = receipt["bounds"][p["id"]]
            if "scrim" in p:
                demand(receipt.get("photo_scrims", {}).get(p["id"]) == fit_scrim(doc, p, actual),
                       f'{p["id"]}: photo scrim receipt differs')
            demand(set(actual) == set(p["layouts"][name]), "Receipt does not match selected objects")
            for b in p["blocks"]:
                box = actual[b["id"]]
                ref = p["layouts"][name][b["id"]]
                demand(
                    all(abs(v - u) < 1.5 for v, u in zip(box[:3], ref[:3]))
                    and (0 < box[3] <= ref[3] + 1 if b.get("fit_height") else abs(box[3] - ref[3]) < 1.5),
                    "Selected bounds do not match",
                )
        print(json.dumps(audit(doc, receipt["bounds"], folder / "final.pptx")))
        return
    receipts = {}
    for path in args.trial_receipt:
        obj = json.loads(path.read_text(encoding="utf-8"))
        receipts[obj["page"]] = obj
    layouts = {}
    routes = {}
    with ExitStack() as stack:
        client = None
        unavailable = None
        for p in doc["pages"]:
            name = layout_name(p)
            route = p.get("route", "auto")
            proof = receipts.get(p["id"])
            if len(p["layouts"]) > 1:
                demand(
                    proof
                    and proof["design_sha256"] == page_hash(doc, p)
                    and proof.get("reference") == json.loads(json.dumps(picks[p["id"]]))
                    and set(proof["measured"]) == set(p["layouts"]),
                    f"Supply matching --trial-receipt for {p['id']}",
                )
            browser_page = needs_browser(p)
            if browser_page or args.preview_native:
                if client is None and unavailable is None:
                    try:
                        client = stack.enter_context(browser_session())
                    except BrowserUnavailable as err:
                        unavailable = str(err)
                if route == "browser" and unavailable:
                    raise BrowserUnavailable(unavailable)
            measured = (
                capture(client, doc, p, name, folder)
                if client and (browser_page or args.preview_native)
                else None
            )
            use_browser = measured is not None and browser_page
            layouts[p["id"]] = measured if use_browser else geometry(p["layouts"][name])
            routes[p["id"]] = {
                "requested": route,
                "used": "browser" if use_browser else "native",
                "composition": name,
                "reason": p.get("reason", ""),
            }
            if unavailable and browser_page:
                routes[p["id"]]["fallback"] = unavailable.splitlines()[0]
            if proof and use_browser:
                prev = proof["measured"][name]
                demand(
                    set(prev) == set(measured)
                    and all(
                        all(abs(x - y) <= 1 for x, y in zip(v, prev[k])) for k, v in measured.items()
                    ),
                    "Selected proof drifted; rerun trial",
                )
    path = folder / "final.pptx"
    build(doc, layouts, path)
    counts = audit(doc, layouts, path)
    companions = {
        p["id"] + "/" + b["id"]: b["review_on_edit"]
        for p in doc["pages"]
        for b in p["blocks"]
        if b.get("review_on_edit")
    }
    write(
        folder / "receipt.json",
        {
            "artboard_revision": 4,
            "appearance": appearance,
            "photo_scrims": {p["id"]: fit_scrim(doc, p, layouts[p["id"]])
                            for p in doc["pages"] if "scrim" in p},
            "source_sha256": sha(args.artboards),
            "assets": asset_hashes(doc),
            "pptx_sha256": sha(path),
            "routes": routes,
            "bounds": layouts,
            "reference_cases": picks,
            "review_on_edit": companions,
            **counts,
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "verify", "trial", "plan-cases"])
    parser.add_argument("--artboards", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--page")
    parser.add_argument("--trial-receipt", type=Path, action="append", default=[])
    parser.add_argument("--preview-native", action="store_true")
    args = parser.parse_args()
    if args.action == "verify":
        run(args, args.out)
        return
    dest = args.out.resolve()
    demand(not dest.exists(), f"Use a new output directory: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "export"
        stage.mkdir()
        run(args, stage)
        stage.rename(dest)


if __name__ == "__main__":
    main()
