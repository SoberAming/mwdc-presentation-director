"""Validate and append evidence to the brand visual-learning catalog."""

import argparse
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile


STATUSES = {"observed", "trial", "reusable", "retired"}
ATTRIBUTIONS = {"editor", "brand-artifact", "author-commentary"}
RESULTS = {"pass", "fail", "partial"}
LOCAL_PATH = re.compile(
    r"^\s*/{1,2}[^/\s]|(?<![a-z0-9_/])"
    r"(?:[a-z]:[\\/]|\\\\|file://|/(?:Users|home|Volumes|mnt|private|tmp)/)",
    re.IGNORECASE,
)


def require_object(value, context):
    if not isinstance(value, dict):
        raise ValueError(f"{context} must be an object")
    return value


def require_array(value, context):
    if not isinstance(value, list):
        raise ValueError(f"{context} must be an array")
    return value


def require_text(record, key, context):
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}.{key} must be nonempty text")
    if key in {"id", "case_id", "project_id"} and value != value.strip():
        raise ValueError(f"{context}.{key} must not have surrounding whitespace")
    return value


def require_choice(record, key, allowed, context):
    value = require_text(record, key, context)
    if value not in allowed:
        raise ValueError(f"{context}.{key} must be one of {', '.join(sorted(allowed))}")
    return value


def indexed_records(value, context):
    records = {}
    for index, item in enumerate(require_array(value, context), start=1):
        location = f"{context}[{index}]"
        record = require_object(item, location)
        record_id = require_text(record, "id", location)
        if record_id in records:
            raise ValueError(f"{location} repeats an id")
        records[record_id] = record
    return records


def reject_local_paths(value):
    if isinstance(value, dict):
        for key, item in value.items():
            reject_local_paths(key)
            reject_local_paths(item)
    elif isinstance(value, list):
        for item in value:
            reject_local_paths(item)
    elif isinstance(value, str) and LOCAL_PATH.search(value):
        raise ValueError("catalog records must omit local absolute source paths")


def documented_observations(rule, page_counts, case_lineages, context):
    notes = require_array(rule.get("observations"), f"{context}.observations")
    if not notes:
        raise ValueError(f"{context}.observations must contain evidence")
    sources = set()
    for index, item in enumerate(notes, start=1):
        location = f"{context}.observations[{index}]"
        note = require_object(item, location)
        case_id = require_text(note, "case_id", location)
        if case_id not in page_counts:
            raise ValueError(f"{location}.case_id must identify a known case")
        attribution = require_choice(note, "attribution", ATTRIBUTIONS, location)
        require_text(note, "summary", location)
        pages = require_array(note.get("pages"), f"{location}.pages")
        max_page = page_counts[case_id]
        if not pages or any(type(page) is not int or not 1 <= page <= max_page for page in pages):
            raise ValueError(f"{location}.pages must contain page numbers from 1 to {max_page}")
        if len(set(pages)) != len(pages):
            raise ValueError(f"{location}.pages must not contain duplicates")
        lineage = case_lineages[case_id].get(attribution)
        if lineage is not None:
            sources.add((case_id, lineage))
    return sources


def passed_projects(rule, context):
    records = indexed_records(rule.get("validation", []), f"{context}.validation")
    passing = set()
    for index, record in enumerate(records.values(), start=1):
        location = f"{context}.validation[{index}]"
        project = require_text(record, "project_id", location)
        result = require_choice(record, "result", RESULTS, location)
        require_text(record, "scope", location)
        if result == "pass":
            passing.add(project)
    return passing


def validate_library(value):
    library = require_object(value, "library")
    reject_local_paths(library)
    if type(library.get("schema_version")) is not int or library["schema_version"] != 1:
        raise ValueError("library.schema_version must be 1")
    require_text(library, "library_version", "library")

    page_counts = {}
    case_lineages = {}
    cases = indexed_records(library.get("cases"), "cases")
    for index, (case_id, case) in enumerate(cases.items(), start=1):
        context = f"cases[{index}]"
        require_text(case, "title", context)
        require_text(case, "source_kind", context)
        count = case.get("page_count")
        if type(count) is not int or count < 1:
            raise ValueError(f"{context}.page_count must be a positive integer")
        page_counts[case_id] = count
        lineage_context = f"{context}.evidence_lineage"
        lineages = require_object(case.get("evidence_lineage", {}), lineage_context)
        if lineages.keys() - ATTRIBUTIONS:
            raise ValueError(f"{lineage_context} keys must be known attributions")
        for attribution in lineages:
            lineage = require_text(lineages, attribution, lineage_context)
            if lineage != lineage.strip():
                raise ValueError(f"{lineage_context}.{attribution} must not have surrounding whitespace")
        case_lineages[case_id] = lineages

    rules = indexed_records(library.get("rules"), "rules")
    for index, rule in enumerate(rules.values(), start=1):
        context = f"rules[{index}]"
        require_text(rule, "title", context)
        status = require_choice(rule, "status", STATUSES, context)
        sources = documented_observations(rule, page_counts, case_lineages, context)
        projects = passed_projects(rule, context)
        if status in {"trial", "reusable"} and not projects:
            raise ValueError(f"{context} needs at least one passing validation")
        if status == "reusable" and len(projects) < 2:
            case_ids = {case_id for case_id, _ in sources}
            lineages = {lineage for _, lineage in sources}
            if len(case_ids) < 2 or len(lineages) < 2:
                raise ValueError(
                    f"{context} needs two passing projects or observations in "
                    "two different cases with distinct documented lineages"
                )


def append_records(existing, incoming, context):
    combined = indexed_records(existing, context)
    additions = indexed_records(incoming, f"incoming {context}")
    for record_id, record in additions.items():
        if record_id in combined and stable_json(combined[record_id]) != stable_json(record):
            raise ValueError(f"incoming {context} conflicts with an existing id")
        combined[record_id] = record
    return list(combined.values()), len(combined) - len(existing)


def append_observations(rules, direct_rule_ids, case_id, incoming):
    by_id = {rule["id"]: rule for rule in rules}
    added = 0
    for index, item in enumerate(require_array(incoming, "addition.observations"), start=1):
        context = f"addition.observations[{index}]"
        entry = require_object(item, context)
        if set(entry) != {"rule_id", "observation"}:
            raise ValueError(f"{context} must contain exactly rule_id and observation")
        rule_id = require_text(entry, "rule_id", context)
        if rule_id not in by_id:
            raise ValueError(f"{context}.rule_id must identify an existing rule")
        if rule_id in direct_rule_ids:
            raise ValueError(f"{context}.rule_id must not also be supplied in addition.rules")
        location = f"{context}.observation"
        note = require_object(entry["observation"], location)
        if require_text(note, "case_id", location) != case_id:
            raise ValueError(f"{location}.case_id must match addition.case.id")
        rule = by_id[rule_id]
        existing = rule["observations"]
        note_json = stable_json(note)
        if any(stable_json(previous) == note_json for previous in existing):
            continue
        by_id[rule_id] = {**rule, "observations": [*existing, note]}
        added += 1
    return list(by_id.values()), added


def propose_append(library, addition):
    validate_library(library)
    addition = require_object(addition, "addition")
    if set(addition) not in ({"case", "rules"}, {"case", "rules", "observations"}):
        raise ValueError("addition must contain case and rules, with optional observations")
    cases, cases_added = append_records(library["cases"], [addition["case"]], "cases")
    rules, rules_added = append_records(library["rules"], addition["rules"], "rules")
    rules, observations_added = append_observations(
        rules, {rule["id"] for rule in addition["rules"]},
        addition["case"]["id"], addition.get("observations", []),
    )
    proposed = {**library, "cases": cases, "rules": rules}
    validate_library(proposed)
    return proposed, (cases_added, rules_added, observations_added)


def strict_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("JSON must not repeat an object key")
        value[key] = item
    return value


def invalid_constant(_value):
    raise ValueError("JSON must use finite numbers")


def finite_float(raw):
    value = float(raw)
    if not math.isfinite(value):
        invalid_constant(raw)
    return value


def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig"),
        object_pairs_hook=strict_object,
        parse_constant=invalid_constant,
        parse_float=finite_float,
    )


def stable_json(value):
    """Compare JSON records without treating Python booleans as numbers."""
    return json.dumps(value, sort_keys=True, allow_nan=False)


@contextmanager
def write_lock(path):
    lock = path.with_name(f".{path.name}.lock")
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError("catalog is locked by another append") from None
    try:
        os.close(descriptor)
        yield
    finally:
        lock.unlink()


def replace_json(path, value):
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=f".{path.name}.", suffix=".tmp",
            mode="w", encoding="utf-8", newline="\n", delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def append_file(path, addition, write):
    if write:
        path = path.resolve()
        with write_lock(path):
            proposed, counts = propose_append(read_json(path), addition)
            if any(counts):
                replace_json(path, proposed)
    else:
        _, counts = propose_append(read_json(path), addition)

    cases_added, rules_added, observations_added = counts
    if not any(counts):
        print("No changes. These records already exist.")
    else:
        label = "Appended" if write else "Dry run. Would append"
        if "observations" in addition:
            print(f"{label} {cases_added} case(s), {rules_added} rule(s), "
                  f"and {observations_added} supporting observation(s).")
        else:
            print(f"{label} {cases_added} case(s) and {rules_added} rule(s).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    check = subcommands.add_parser("check", help="validate an existing catalog")
    check.add_argument("library", type=Path)
    append = subcommands.add_parser("append", help="validate and append a batch")
    append.add_argument("library", type=Path)
    append.add_argument("addition", type=Path)
    append.add_argument("--write", action="store_true", help="persist the validated append")
    args = parser.parse_args()

    try:
        if args.command == "check":
            library = read_json(args.library)
            validate_library(library)
            print(f"Valid catalog: {len(library['cases'])} case(s), {len(library['rules'])} rule(s).")
        else:
            append_file(args.library, read_json(args.addition), args.write)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
