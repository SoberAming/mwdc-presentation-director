"""Apply the existing font-role planner to an editable PPTX visual specification."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import SubprocessError
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brand-engine"))
import typography


ROLE_BRIDGE = {
    "title": "title", "lead": "subtitle", "node": "label", "body": "body",
    "number": "number",
}
POLICY_SCHEMA = 1
TITLE_PROFILES = (
    ("editorial-book", re.compile(r"图书馆|书店|阅读|出版|博物馆|展览|\blibrary\b|\bmuseum\b|\bpublishing\b", re.I)),
    ("industrial", re.compile(r"车间|产线|装配|制造|工装|质检|设备巡检|\bmanufacturing\b|\bproduction line\b|\bfactory\b", re.I)),
)
EDITORIAL = {"editorial", "editorial-book", "premium-brand", "beauty-studio"}
CHOSEN_REASONS = {"reference", "profile", "profile_fallback", "brand_lock"}
UNCHOSEN_REASONS = {"not_required", "existing_family_unverified"}
SCRIPT_ROLES = {"cjk": "east_asian", "latin": "latin"}


def used_text(brief, contract):
    titles, leads, nodes, paragraphs, numbers = [], [], [], [], []
    for page in brief["pages"]:
        titles.append(page["title"])
        leads.append(page.get("lead", ""))
        paragraphs.extend([page.get("note", ""), page.get("footer", ""), (page.get("figure") or {}).get("caption", "")])
        paragraphs.append(((page.get("figure") or {}).get("mark") or {}).get("label", ""))
        role = contract["roles"][page["role"]]
        if role["composition"] == "matrix":
            relation = brief.get("relationships", {}).get(str(page["number"]), {})
            nodes.extend(item["title"] for axis in ("rows", "columns") for item in relation.get(axis, ()))
        for item in page.get("items", ()):
            nodes.append(item["title"])
            if role["composition"] == "bars":
                numbers.append(item.get("body", ""))
            else:
                paragraphs.append(item.get("body", ""))
    # Empty roles should not trigger synthetic glyph checks.
    return {
        "hero": "", "title": "\n".join(titles), "subtitle": "\n".join(leads),
        "body": "\n".join([*paragraphs, brief.get("footer", "")]),
        "label": "\n".join(nodes), "footnote": "", "number": "\n".join(numbers),
    }


def title_weights(brief, contract):
    roles = (contract["roles"][page["role"]] for page in brief["pages"])
    return {700 if role.get("title_weight", "regular" if role["composition"] == "cover" else "bold") == "bold"
            else 400 for role in roles}


def writer_weights(brief, contract):
    return {"title": max(title_weights(brief, contract)), "label": 700}


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path else default


def apply_plan(spec, plan, locks):
    type_spec = spec["typography"]
    explicit = type_spec.get("faces", {})
    faces, decisions = {}, {}
    for role, target in ROLE_BRIDGE.items():
        chosen = {}
        decisions[role] = {}
        for script, attr in SCRIPT_ROLES.items():
            result = plan["roles"][target]["fonts"][script]
            kind = typography.ROLES[target][0]
            locked = locks.get(f"{script}_{target}", locks.get(f"{script}_{kind}"))
            if result["status"] == "blocked_locked_font":
                raise ValueError(f"cannot verify locked font for {role}.{attr}: {locked}")
            planned = result.get("family")
            if attr in explicit.get(role, {}):
                chosen[attr] = explicit[role][attr]
                if locked and typography.norm(locked) != typography.norm(chosen[attr]):
                    raise ValueError(f"explicit face conflicts with the brand lock for {role}.{attr}")
                decisions[role][attr] = "explicit_contract"
            elif planned:
                chosen[attr] = planned
                decisions[role][attr] = "brand_lock" if locked else result.get("preference", {}).get("selection", "profile")
            else:
                decisions[role][attr] = "not_required" if result["status"] == "not_required" else "existing_family_unverified"
        if chosen:
            faces[role] = chosen
    type_spec["faces"] = {**explicit, **faces}
    return decisions


def selection_settings(brief, spec):
    settings = spec["typography"].get("font_selection", {})
    if not isinstance(settings, dict) or settings.keys() - {"mode", "profile", "preferences", "locks"}:
        raise ValueError("typography.font_selection supports mode, profile, preferences and locks")
    mode = settings.get("mode", "auto")
    if mode not in ("auto", "locked"):
        raise ValueError("typography.font_selection.mode must be auto or locked")
    locks = settings.get("locks", {})
    valid_locks = {f"{script}_{role}" for script in SCRIPT_ROLES for role in typography.ROLES}
    if not isinstance(locks, dict) or locks.keys() - valid_locks or any(
        not isinstance(name, str) or not name.strip() for name in locks.values()
    ):
        raise ValueError("typography.font_selection.locks requires nonempty font names keyed by font role")
    preferences = typography.check_preferences(settings.get("preferences", {}))
    direction = brief.get("visual_direction")
    profile = settings.get("profile", direction)
    if profile is not None:
        if not isinstance(profile, str) or profile not in typography.CAT["profiles"]:
            raise ValueError("font profile must be an existing style ID from the font catalog")
        reason = "font_profile" if "profile" in settings else "visual_direction"
    else:
        names = " ".join([brief["project"], *[p["title"] for p in brief["pages"][:2]]])
        profile = next((tag for tag, pattern in TITLE_PROFILES if pattern.search(names)), "consulting")
        reason = "topic_cues" if profile != "consulting" else "neutral_default"
    return mode, profile, reason, preferences, locks


def normal_preferences(profile, weights, overrides):
    # Offer system fonts alongside the catalog. The planner verifies
    # coverage and real weight before writing the chosen names.
    is_editorial = profile in EDITORIAL
    body = ["DengXian", "Hiragino Sans GB", "Source Han Sans CN", "Microsoft YaHei"]
    title = body if not is_editorial else (
        ["STZhongsong", "Songti SC", "SimSun"] if weights["title"] == 400
        else ["Songti SC", "Source Han Serif CN"]
    )
    defaults = {
        role: {
            "cjk": title if role == "title" else body,
            "latin": ["Georgia", "Times New Roman"] if role == "title" and is_editorial else ["Inter", "Arial"],
        }
        for role in ROLE_BRIDGE.values()
    }
    if profile in {"industrial", "fabrication-lab"}:
        defaults["number"]["latin"] = ["IBM Plex Mono", "Consolas", "Arial"]
    for role, preference in overrides.items():
        defaults.setdefault(role, {}).update(preference)
    return defaults


def effective_sha(spec):
    encoded = json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256(encoded).hexdigest()


def check_mixed_title_weight(title_fonts, text, rows, locks, explicit):
    # The choice was verified in bold; cover and body may also need the regular face.
    for script, result in title_fonts.items():
        family = result.get("family")
        if not family or SCRIPT_ROLES[script] in explicit:
            continue
        regular = typography.choose([], rows, typography.chars(text, script), 400, locked=family)
        if regular.get("family"):
            continue
        if f"{script}_title" in locks:
            raise ValueError(f"locked title font has no verified regular face: {family}")
        title_fonts[script] = {"status": "no_verified_static_face"}


def resolve_default_fonts(brief, spec):
    mode, profile, reason, preferences, locks = selection_settings(brief, spec)
    record = {"schema": POLICY_SCHEMA, "mode": mode, "profile": profile, "profile_reason": reason}
    if mode == "locked":
        return {**record, "result": "contract_locked", "roles": {}, "effective_spec_sha256": effective_sha(spec)}
    weights = writer_weights(brief, spec)
    inventory_available = True
    try:
        rows = typography.inventory()
    except (OSError, SubprocessError):
        rows = ()
        inventory_available = False
    texts = used_text(brief, spec)
    plan = typography.plan(profile, texts, rows, locks,
                           preferences=normal_preferences(profile, weights, preferences), weights=weights)
    if title_weights(brief, spec) == {400, 700}:
        check_mixed_title_weight(plan["roles"]["title"]["fonts"], texts["title"], rows, locks,
                                 spec["typography"].get("faces", {}).get("title", {}))
    roles = apply_plan(spec, plan, locks)
    return {**record, "result": "planned" if inventory_available else "inventory_unavailable",
            "roles": roles, "effective_spec_sha256": effective_sha(spec)}


def fonts_from_receipt(brief, spec, receipt, exact=False):
    record = receipt.get("font_selection")
    if record is None:
        return
    if exact:
        raise ValueError("exact font verification requires a build in exact font mode")
    mode, profile, reason, _, locks = selection_settings(brief, spec)
    if not isinstance(record, dict) or (
        record.get("schema"), record.get("mode"), record.get("profile"), record.get("profile_reason")
    ) != (POLICY_SCHEMA, mode, profile, reason):
        raise ValueError("font selection in receipt differs from the original intent")
    expected, applied = spec["typography"], receipt.get("used_typography")
    if not isinstance(applied, dict) or any(applied.get(k) != v for k, v in expected.items() if k != "faces"):
        raise ValueError("the recorded font selection rewrites the original font contract")
    if applied.keys() - expected.keys() - {"faces"}:
        raise ValueError("the recorded font selection contains an unexpected override")
    if mode == "locked":
        if expected != applied or record.get("result") != "contract_locked" or record.get("roles") != {}:
            raise ValueError("locked font selection in receipt differs from the original contract")
    else:
        selected = applied.get("faces", {})
        original = expected.get("faces", {})
        records = record.get("roles")
        if record.get("result") not in {"planned", "inventory_unavailable"} or (
            not isinstance(records, dict) or records.keys() != ROLE_BRIDGE.keys()
        ):
            raise ValueError("font selection receipt requires per-role evidence")
        for role, target in ROLE_BRIDGE.items():
            steps = records[role]
            if not isinstance(steps, dict) or steps.keys() != set(SCRIPT_ROLES.values()):
                raise ValueError("font selection receipt requires per-script evidence")
            for script, attr in SCRIPT_ROLES.items():
                declared = original.get(role, {}).get(attr)
                chosen = selected.get(role, {}).get(attr)
                step = steps[attr]
                if declared is not None:
                    valid = chosen == declared and step == "explicit_contract"
                else:
                    locked = locks.get(f"{script}_{target}", locks.get(f"{script}_{typography.ROLES[target][0]}"))
                    valid = step in (CHOSEN_REASONS if chosen else UNCHOSEN_REASONS)
                    if step == "brand_lock" or (locked and step != "not_required"):
                        valid = bool(chosen and locked and typography.norm(chosen) == typography.norm(locked) and step == "brand_lock")
                if not valid:
                    raise ValueError(f"font selection receipt disagrees with {role}.{attr}")
    spec["typography"] = applied
    if record.get("effective_spec_sha256") != effective_sha(spec):
        raise ValueError("effective font specification fingerprint differs from the build receipt")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for field in ("brief", "contract", "out"):
        ap.add_argument("--" + field, type=Path, required=True)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--style", choices=typography.CAT["profiles"], required=True)
    ap.add_argument("--preferences", type=Path)
    ap.add_argument("--locks", type=Path)
    ap.add_argument("--font-dir", action="append", default=[])
    args = ap.parse_args()
    inputs = {v.resolve() for v in (args.brief, args.contract, args.preferences, args.locks) if v}
    outputs = [args.out.resolve(), *([args.report.resolve()] if args.report else [])]
    if inputs.intersection(outputs) or len(set(outputs)) != len(outputs):
        ap.error("write the effective contract and font report to separate new paths")
    try:
        brief, spec = load(args.brief), load(args.contract)
        locks = load(args.locks, {})
        plan = typography.plan(
            args.style, used_text(brief, spec), typography.inventory(args.font_dir),
            locks, preferences=load(args.preferences), weights=writer_weights(brief, spec),
        )
        decisions = apply_plan(spec, plan, locks)
        for dest, data in ((args.out, spec), (args.report, {**plan, "visual_roles": decisions})):
            if dest:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, KeyError, ValueError) as exc:
        ap.exit(2, f"Font planning failed: {exc}\n")
    print(json.dumps({"status": "planned", "faces": spec["typography"]["faces"],
                      "visual_roles": decisions}, ensure_ascii=True))


if __name__ == "__main__":
    main()
