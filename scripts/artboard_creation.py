"""Resolve which visual constraints apply before the new-deck composition."""
from artboard_model import demand

LOCK_SOURCES = {"user-request", "existing-master", "brand-guideline"}
INTENTS = {"new", "revision", "preserve"}


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def broad_backdrop(page, canvas):
    """A near-full-bleed picture or opaque artwork covers the slide fill."""
    w, h = canvas
    covers = {b["id"] for b in page["blocks"] if b["kind"] == "photo" or
              b["kind"] == "rect" and b.get("style", {}).get("fill")}
    layouts = page.get("layouts", {})
    if not layouts:
        return False
    # The same automatic base must be useful in each trial layout.
    return all(any(bw*bh >= .86*w*h for key, (_, _, bw, bh) in areas.items() if key in covers)
               for areas in layouts.values())


def surface_task(page, canvas):
    if broad_backdrop(page, canvas):
        return "full-bleed-art"
    if any(b["kind"] in ("table", "chart") for b in page["blocks"]):
        return "evidence"
    text_load = sum(len(b["text"]) for b in page["blocks"] if b["kind"] in ("text", "node"))
    if text_load > 420:
        return "dense-copy"
    return "open-layout"


def prepare_creation(doc):
    intent = doc.get("design_intent", "new" if nonempty(doc.get("request")) else "legacy")
    demand(isinstance(intent, str) and ("design_intent" not in doc or intent in INTENTS),
           "design_intent must be new, revision or preserve")
    pages = doc["pages"]
    surfaces = {}
    for page in pages:
        lock = page.get("frame_lock")
        if "frame_lock" in page:
            demand(isinstance(lock, dict) and isinstance(lock.get("source"), str) and
                   lock["source"] in LOCK_SOURCES and nonempty(lock.get("reason")),
                   "frame_lock needs a supplied constraint source and a concrete reason")
            page["frame_locked"] = True
        if intent != "new":
            continue
        surface = page.get("surface", {})
        demand(isinstance(surface, dict), "surface must be an object")
        if "reason" in surface:
            demand(nonempty(surface["reason"]), "surface reason must be nonempty")
        task = surface_task(page, doc["canvas"])
        dropped = bool(page.get("frame_locked")) and lock is None
        if dropped:
            page.pop("frame_locked")
        decision = {"intent": intent, "page_task": task,
                    "frame": "released-unsourced" if dropped else "preserved" if lock else "open"}
        if lock:
            decision["frame_source"] = lock["source"]
            decision["frame_reason"] = lock["reason"]
        page["_design_decision"] = decision
        if task == "open-layout" and not lock:
            surfaces[page["id"]] = (page, surface)

    # Recovery only applies to a blanket flat choice. A chosen flat page can sit next to richer ones.
    if surfaces and all(s.get("kind") == "flat" for _, s in surfaces.values()):
        for page, surface in surfaces.values():
            if not surface.get("reason"):
                page["surface"] = {**surface, "kind":"auto"}
                page["_design_decision"]["surface"] = "reopened-blanket-flat"
