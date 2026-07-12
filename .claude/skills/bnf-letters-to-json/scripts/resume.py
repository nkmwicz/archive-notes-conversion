#!/usr/bin/env python3
"""
Pre-processing step for the bnf-letters-to-json skill.

Pure text processing: figures out where a batch should resume, slices the
next batch of raw outline entries out of bnf-notes/<shelfmark>.md, and
gives each entry a *hint* classification (letter / merge-continuation /
annotation) based on known header patterns. It makes no historical or
editorial judgment calls -- that stays with the model, using the raw text
this script hands back.

Usage:
    python3 resume.py [shelfmark] [--batch-size N]

Emits a JSON "work packet" to stdout.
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

# Loose: just checks the outline follows "<sender> to/au/a la <recipient> (date, place)".
LETTER_HEADER_RE = re.compile(
    r'.+?\s+(?:to|au|a la|a)\s+.+?\([^,()]+,[^()]+\)', re.IGNORECASE
)

MERGE_TRIGGERS = [
    r'd[ée]chiffr[ée] de la pr[ée]c[ée]dente',
    r'dechifre de la precedente',
    r'deciphered (?:letter|part|copy|copies) of the above',
    r'decipher(?:ed)? (?:of|parts? of) (?:the |)?preceding',
    r'duplicate of the above',
    r'deciphered cop(?:y|ies)',
    r'deciphered parts? of the preceding',
]
MERGE_RE = re.compile('|'.join(MERGE_TRIGGERS), re.IGNORECASE)


def parse_entries(md_path: Path):
    """Split the .md into top-level outline entries, each with its full raw text block."""
    lines = md_path.read_text(encoding="utf-8").split("\n")
    starts = []
    for i, line in enumerate(lines):
        m = TOP_LEVEL_RE.match(line)
        if m:
            starts.append((i, int(m.group(1)), m.group(2).strip()))

    numbers = [n for _, n, _ in starts]
    expected = list(range(1, len(numbers) + 1))
    if numbers != expected:
        print(
            f"WARNING: top-level entry numbers are not a clean 1..N sequence "
            f"(found {len(numbers)} entries, first few: {numbers[:5]})",
            file=sys.stderr,
        )

    entries = {}
    for idx, (line_i, num, header) in enumerate(starts):
        end_i = starts[idx + 1][0] if idx + 1 < len(starts) else len(lines)
        raw_block = "\n".join(lines[line_i:end_i]).rstrip("\n")
        entries[num] = {"number": num, "header": header, "rawBlock": raw_block}
    return entries


def classify(entry):
    h = entry["header"]
    if MERGE_RE.search(h):
        return "merge_candidate"
    if LETTER_HEADER_RE.search(h):
        return "letter"
    return "annotation_candidate"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shelfmark", nargs="?", default="fr16143")
    ap.add_argument("--batch-size", type=int, default=20)
    args = ap.parse_args()

    md_path = NOTES_DIR / f"{args.shelfmark}.md"
    json_path = JSON_DIR / f"{args.shelfmark}.json"

    if not md_path.exists():
        print(f"ERROR: {md_path} does not exist", file=sys.stderr)
        sys.exit(1)

    entries = parse_entries(md_path)
    total = len(entries)

    existing_letters = []
    if json_path.exists():
        existing = json.loads(json_path.read_text(encoding="utf-8"))
        existing_letters = existing.get("letters", [])

    covered = sorted(set(n for l in existing_letters for n in l["entryNumbers"]))
    max_entry = max(covered) if covered else 0
    start = max_entry + 1

    if start > total:
        packet = {
            "shelfmark": args.shelfmark,
            "sourceFile": f"bnf-notes/{args.shelfmark}.md",
            "totalEntries": total,
            "resumeAt": start,
            "done": True,
            "batchEntries": [],
            "entries": [],
        }
        print(json.dumps(packet, ensure_ascii=False, indent=2))
        return

    batch_numbers = []
    n = start
    while n <= total and len(batch_numbers) < args.batch_size:
        batch_numbers.append(n)
        n += 1
    # Don't stop mid-merge: keep extending while the next entry looks like
    # a continuation of the last one in the batch.
    while n <= total and classify(entries[n]) == "merge_candidate":
        batch_numbers.append(n)
        n += 1

    packet = {
        "shelfmark": args.shelfmark,
        "sourceFile": f"bnf-notes/{args.shelfmark}.md",
        "totalEntries": total,
        "resumeAt": start,
        "done": False,
        "batchEntries": batch_numbers,
        "existingLetterEntryNumbers": covered,
        "entries": [
            {
                "number": num,
                "header": entries[num]["header"],
                "classificationHint": classify(entries[num]),
                "rawBlock": entries[num]["rawBlock"],
            }
            for num in batch_numbers
        ],
    }
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
