"""Produce or independently accept a final editable deck. Bind the receipt to its bytes."""
import argparse
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from pptx import Presentation
from artboard_model import demand, sha


ROOT = Path(__file__).resolve().parents[1]


def identity():
    return {"name":"mwdc-presentation-director",
            "version":json.loads((ROOT / "package.json").read_text(encoding="utf-8-sig"))["version"],
            "entry_sha256":sha(ROOT / "SKILL.md")}


def inventory(path):
    deck = Presentation(path)
    demand(len(deck.slides) > 0, "Empty PowerPoint")
    return [{"page":number, "native_text":sum(s.has_text_frame and bool(s.text.strip()) for s in slide.shapes),
             "native_tables":sum(s.has_table for s in slide.shapes), "native_charts":sum(s.has_chart for s in slide.shapes),
             "pictures":len(slide.shapes._spTree.xpath("./p:pic")), "connections":len(slide.shapes._spTree.xpath("./p:cxnSp"))}
            for number,slide in enumerate(deck.slides,1)]


def produce(spec, target, supplied):
    from artboard_model import load
    from artboard_project import run
    doc = load(spec)
    trials = list(supplied)
    covered = {json.loads(t.read_text(encoding="utf-8-sig"))["page"] for t in trials}
    for p in doc["pages"]:
        if len(p["layouts"]) > 1 and p["id"] not in covered:
            directory = target / "trials" / p["id"]
            directory.mkdir(parents=True)
            args = SimpleNamespace(action="trial", artboards=spec, page=p["id"])
            run(args, directory)
            trials.append(directory / "trial.json")
    args = SimpleNamespace(action="build", artboards=spec, preview_native=False, trial_receipt=trials)
    run(args, target)
    args.action = "verify"
    run(args, target)
    built = json.loads((target / "receipt.json").read_text(encoding="utf-8"))
    return {"kind":"skill_build", "generator":"artboard_native", "source_sha256":sha(spec),
            "build_receipt_sha256":sha(target / "receipt.json"), "route_by_page":built["routes"],
            "trial_receipts":[sha(t) for t in trials]}


def check_reading(pptx, checks, stage):
    if checks is None:
        return {}
    contract = json.loads(checks.read_text(encoding="utf-8-sig"))
    demand(isinstance(contract.get("checks"),list) and contract["checks"], "Empty reading checks")
    path = stage / "reading-audit.json"
    result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/slide_reading_audit.py"),
                             "--pptx", str(pptx), "--checks", str(checks), "--out", str(path)])
    demand(result.returncode == 0 and path.is_file(), "Reading checks failed for the final deck")
    return {"checks_sha256":sha(checks), "reading_receipt_sha256":sha(path)}


def verify_identity(pptx, file):
    receipt = json.loads(file.read_text(encoding="utf-8-sig"))
    demand(receipt.get("schema") == "pptx-delivery/1", "Unknown delivery receipt")
    demand(sha(pptx) == receipt["pptx_sha256"], "Delivered PowerPoint bytes differ")
    demand(inventory(pptx) == receipt["objects"], "Delivered object inventory differs")
    demand(receipt["kind"] in ("skill_build","external_review"), "Unknown delivery route")
    if receipt["kind"] == "skill_build":
        companion = file.parent / "receipt.json"
        demand(sha(companion) == receipt["build_receipt_sha256"], "Build receipt differs")
        built = json.loads(companion.read_text(encoding="utf-8-sig"))
        demand(built["pptx_sha256"] == receipt["pptx_sha256"], "Different producer output")
    if "reading_receipt_sha256" in receipt:
        demand(sha(file.parent / "reading-audit.json") == receipt["reading_receipt_sha256"],
               "Reading receipt differs")
    print(json.dumps({"route":receipt["kind"], "skill":receipt["skill"], "pptx_sha256":receipt["pptx_sha256"]}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("deliver","accept-external","check-delivery"))
    parser.add_argument("--artboards",type=Path)
    parser.add_argument("--pptx",type=Path)
    parser.add_argument("--receipt",type=Path)
    parser.add_argument("--checks",type=Path)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--generator")
    parser.add_argument("--trial-receipt", type=Path,action="append",default=[])
    args = parser.parse_args()
    if args.action == "check-delivery":
        if not args.pptx or not args.receipt:
            parser.error("check-delivery needs --pptx and --receipt")
        return verify_identity(args.pptx,args.receipt)
    if not args.out or args.out.exists():
        parser.error("Supply --out with a new directory")
    if args.action == "deliver" and not args.artboards:
        parser.error("deliver needs --artboards")
    if args.action == "accept-external" and not (args.pptx and args.checks and args.generator):
        parser.error("accept-external needs --pptx, --generator and object/reading --checks")
    args.out.parent.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=args.out.parent) as temp:
        stage = Path(temp) / "output"
        stage.mkdir()
        if args.action == "deliver":
            info = produce(args.artboards,stage,args.trial_receipt)
        else:
            copyfile(args.pptx,stage / "final.pptx")
            info = {"kind":"external_review", "generator":args.generator, "generator_evidence":"operator_declared"}
        deck = stage / "final.pptx"
        items = inventory(deck)
        if info["kind"] == "external_review":
            demand(any(row["native_text"] or row["native_tables"] or row["native_charts"] or
                       row["connections"] for row in items), "No editable content found in external deck")
        info.update(check_reading(deck,args.checks,stage))
        info.update(schema="pptx-delivery/1",skill=identity(),pptx_sha256=sha(deck),objects=items)
        output = stage / "delivery.json"
        output.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
        verify_identity(deck,output)
        stage.rename(args.out)


if __name__ == "__main__":
    main()
