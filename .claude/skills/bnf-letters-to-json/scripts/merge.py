#!/usr/bin/env python3
"""
Post-processing step for the bnf-letters-to-json skill.

Pure data processing: takes a "batch contract" JSON (produced by the model
after it reads a resume.py work packet and writes the actual Letter/Note
objects), validates it against the schema documented in SKILL.md, merges
it into json-notes/<shelfmark>.json, writes the file, and prints the
Step 7 progress report. Makes no historical or editorial judgment calls.

Usage:
    python3 merge.py <contract.json>

Contract shape:
    {
      "shelfmark": "fr16143",
      "batchEntries": [22, 23, ..., 41],
      "newLetters": [ ...Letter objects for entryNumbers not yet in the file... ],
      "updatedLetters": [ ...Letter objects replacing an existing letter,
                           matched by any shared entryNumber (used when a
                           merge-continuation lands in a later batch than
                           its target letter)... ],
      "skippedAnnotations": [ {"entryNumber": 1, "text": "..."} ]
    }

On validation failure, nothing is written and errors go to stderr with
exit code 1.
"""
import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
NOTES_DIR = REPO_ROOT / "bnf-notes"
JSON_DIR = REPO_ROOT / "json-notes"

TOP_LEVEL_RE = re.compile(r'^\t(\d+)\.\s?(.*)$')
PAGES_RE = re.compile(r'^\d+[rv]?(-\d+[rv]?)?$')
STALE_FOLIO_RE = re.compile(r'\(\d+[ab](?:-\d+[ab])?\)')

REQUIRED_LETTER_FIELDS = [
    "entryNumbers", "title", "authors", "recipients", "date", "dateDisplay",
    "fromLocation", "fromLocationInferred", "toLocation", "toLocationInferred",
    "pages", "significant", "status", "editorialMarkers", "summary", "notes",
]
REQUIRED_NOTE_FIELDS = ["summary", "fullText", "pages", "tags"]
VALID_STATUS = {"converted", "unread", "partial"}
VALID_TAG_TYPES = {"person", "location", "event", "tag"}


def list_entry_numbers(md_path: Path):
    nums = []
    for line in md_path.read_text(encoding="utf-8").split("\n"):
        m = TOP_LEVEL_RE.match(line)
        if m:
            nums.append(int(m.group(1)))
    return nums


def validate_letter(letter, ctx, errors, warnings):
    for f in REQUIRED_LETTER_FIELDS:
        if f not in letter:
            errors.append(f"{ctx}: missing field '{f}'")
    if not letter.get("entryNumbers"):
        errors.append(f"{ctx}: entryNumbers is empty")
    pages = letter.get("pages")
    if pages is None:
        warnings.append(f"{ctx}: pages is null -- no folio citation given anywhere in the source for this entry")
    elif not PAGES_RE.match(pages):
        errors.append(f"{ctx}: pages '{pages}' is not normalized r/v folio format (e.g. '2r-8r')")
    if letter.get("status") not in VALID_STATUS:
        errors.append(f"{ctx}: invalid status '{letter.get('status')}' (expected one of {sorted(VALID_STATUS)})")
    for i, note in enumerate(letter.get("notes", [])):
        nctx = f"{ctx} notes[{i}]"
        for f in REQUIRED_NOTE_FIELDS:
            if f not in note:
                errors.append(f"{nctx}: missing field '{f}'")
        npages = note.get("pages")
        if npages and not PAGES_RE.match(npages):
            errors.append(f"{nctx}: pages '{npages}' is not normalized r/v folio format")
        for t in note.get("tags", []):
            if t.get("type") not in VALID_TAG_TYPES:
                errors.append(f"{nctx}: invalid tag type '{t.get('type')}' on tag {t.get('name')!r}")
        ft = note.get("fullText") or ""
        for m in STALE_FOLIO_RE.finditer(ft):
            warnings.append(f"{nctx}: possible unnormalized folio citation {m.group(0)!r} (expected r/v, not a/b)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("contract", help="Path to the batch contract JSON")
    args = ap.parse_args()

    contract = json.loads(Path(args.contract).read_text(encoding="utf-8"))
    shelfmark = contract["shelfmark"]
    md_path = NOTES_DIR / f"{shelfmark}.md"
    json_path = JSON_DIR / f"{shelfmark}.json"

    if json_path.exists():
        data = json.loads(json_path.read_text(encoding="utf-8"))
    else:
        data = {
            "source": contract.get("source", {
                "shelfmark": shelfmark.upper(),
                "fonds": "Fonds français",
                "archive": "Bibliothèque nationale de France",
                "sourceFile": f"bnf-notes/{shelfmark}.md",
            }),
            "letters": [],
        }

    existing_entry_numbers = set(n for l in data["letters"] for n in l["entryNumbers"])

    new_letters = contract.get("newLetters", [])
    updated_letters = contract.get("updatedLetters", [])
    skipped = contract.get("skippedAnnotations", [])

    errors = []
    warnings = []

    for idx, letter in enumerate(new_letters):
        ctx = f"newLetters[{idx}] (entries {letter.get('entryNumbers')})"
        validate_letter(letter, ctx, errors, warnings)
        overlap = existing_entry_numbers & set(letter.get("entryNumbers", []))
        if overlap:
            errors.append(f"{ctx}: entryNumbers {sorted(overlap)} already exist -- belongs in updatedLetters, not newLetters")

    seen_new = set()
    for idx, letter in enumerate(new_letters):
        dupe = seen_new & set(letter.get("entryNumbers", []))
        if dupe:
            errors.append(f"newLetters[{idx}]: entryNumbers {sorted(dupe)} duplicated within this batch")
        seen_new |= set(letter.get("entryNumbers", []))

    update_targets = []  # (index into data["letters"], new letter dict)
    for idx, letter in enumerate(updated_letters):
        ctx = f"updatedLetters[{idx}] (entries {letter.get('entryNumbers')})"
        validate_letter(letter, ctx, errors, warnings)
        target_idx = None
        for i, existing_letter in enumerate(data["letters"]):
            if set(existing_letter["entryNumbers"]) & set(letter.get("entryNumbers", [])):
                target_idx = i
                break
        if target_idx is None:
            errors.append(f"{ctx}: no existing letter found sharing an entryNumber to update")
        else:
            update_targets.append((target_idx, letter))

    if errors:
        print("VALIDATION FAILED -- nothing written.", file=sys.stderr)
        for e in errors:
            print(f"  ERROR: {e}", file=sys.stderr)
        for w in warnings:
            print(f"  WARN:  {w}", file=sys.stderr)
        sys.exit(1)

    for target_idx, letter in update_targets:
        data["letters"][target_idx] = letter
    data["letters"].extend(new_letters)

    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # --- Step 7 report ---
    total_entries = len(list_entry_numbers(md_path))
    covered = sorted(set(n for l in data["letters"] for n in l["entryNumbers"]))
    max_entry = max(covered) if covered else 0
    batch_entries = contract.get("batchEntries", [])
    unread = [l["entryNumbers"] for l in new_letters + [t[1] for t in update_targets] if l.get("status") == "unread"]
    partial = [l["entryNumbers"] for l in new_letters + [t[1] for t in update_targets] if l.get("status") == "partial"]

    print(f"json-notes/{shelfmark}.json written.")
    if batch_entries:
        print(f"Batch: entries {batch_entries[0]}-{batch_entries[-1]} ({len(batch_entries)} entries)")
    print(f"Letters created: {len(new_letters)}, updated: {len(update_targets)}")
    if skipped:
        print(f"Skipped annotations: {[a['entryNumber'] for a in skipped]}")
    if unread:
        print(f"Flagged unread: {unread}")
    if partial:
        print(f"Flagged partial: {partial}")
    if max_entry >= total_entries:
        print(f"All {total_entries} entries converted.")
    else:
        remaining = total_entries - max_entry
        print(f"{max_entry} of {total_entries} entries converted; {remaining} remain (entries {max_entry + 1}-{total_entries}).")

    if warnings:
        print("\nWarnings:", file=sys.stderr)
        for w in warnings:
            print(f"  WARN: {w}", file=sys.stderr)


if __name__ == "__main__":
    main()
