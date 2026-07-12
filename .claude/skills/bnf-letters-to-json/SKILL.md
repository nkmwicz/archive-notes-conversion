---
name: bnf-letters-to-json
description: Convert a batch of letter entries from a bnf-notes/*.md outline (e.g. bnf-notes/fr16143.md) into structured JSON in json-notes/*.json, following the Letter/Note/Tag schema used to load this archive into Neo4j. Use when the user asks to "convert letters", "generate json", "process fr16143 notes", "continue the json conversion", or similar, for any file under bnf-notes/.
---

# BNF letters → JSON

Converts a batch of outline entries from a `bnf-notes/<shelfmark>.md` file into
structured JSON in `json-notes/<shelfmark>.json`. Each run processes a bounded
number of entries so output stays reviewable, then reports progress and stops.

Read `CLAUDE.md` first if you haven't already this session — it defines the
Neo4j node/relationship schema this JSON must map onto, and the note-taking
conventions (`[?]`, `<encoded>`, `[not read]`, `*****`, folio citations) used
in the source `.md` files.

## Pipeline: scripts bracket the model step

The mechanical parts of this skill (batch bookkeeping, JSON merging,
schema validation, the progress report) are plain text processing with no
historical judgment involved, so they run as scripts rather than burning
model reasoning on them. Only Steps 2–5 — reading the outline entries and
writing the actual Letter/Note content — are the model's job.

1. **`python3 .claude/skills/bnf-letters-to-json/scripts/resume.py
   [shelfmark] [--batch-size N]`** — Step 1. Computes the resume point,
   slices the next batch's raw outline text out of the `.md`, and gives
   each entry a rough `classificationHint` (`letter` / `merge_candidate` /
   `annotation_candidate`). Prints a "work packet" JSON to stdout — redirect
   it to a scratch file and read that. The hints are just a heads-up, not a
   verdict: still apply Steps 2–3 yourself by actually reading each
   `rawBlock`, since header text is often too irregular for a regex to
   classify correctly on its own.
2. Do Steps 2–5 below against the packet's entries as before, building the
   Letter objects.
3. Write a **batch contract** JSON (shape below) with the Letter objects
   you built, and run **`python3
   .claude/skills/bnf-letters-to-json/scripts/merge.py <contract.json>`** —
   this covers Step 6 (merge/write/validate) and Step 7 (progress report).
   If validation fails, it prints errors to stderr and writes nothing —
   fix the contract and rerun rather than hand-editing the JSON file.

Batch contract shape:

```json
{
  "shelfmark": "fr16143",
  "batchEntries": [22, 23, "... every outline entry number in this run's batch, from the packet"],
  "newLetters": [ "... Letter objects (Step 4 shape) for entryNumbers not yet in the file ..." ],
  "updatedLetters": [ "... Letter objects replacing an existing letter, matched by any shared entryNumber (a Step 3 merge whose continuation landed in a later batch than its target) ..." ],
  "skippedAnnotations": [ {"entryNumber": 1, "text": "..."} ]
}
```

`merge.py` matches `updatedLetters` entries to existing letters by
**intersecting `entryNumbers`**, not by array position — the updated
object must include the full merged `entryNumbers` (old + new). It also
lints `fullText` for un-normalized `NNa`/`NNb` folio citations left over
from copy-pasted source text (a warning, not a hard failure) and hard-fails
on non-`r`/`v` `pages` fields, missing required fields, or an invalid
`status`/tag `type`.

## Inputs and defaults

- Source: `bnf-notes/<shelfmark>.md` (default `fr16143.md` unless the user
  names another file).
- Output: `json-notes/<shelfmark>.json` (create if absent, otherwise extend
  it — never overwrite letters already present).
- Batch size: **20 top-level outline entries** per run, unless the user
  explicitly asks for a different number for this run.

## Step 1 — Find where to resume

Run `resume.py` (see **Pipeline** above). It counts all top-level numbered
entries in the source `.md` (single-tab-indented, e.g. `\t2. Jacques de
Germigny...`; lettered sub-points are double-tab-indented, `\t\ta. ...`),
finds the max `entryNumbers` already present in `json-notes/<shelfmark>.json`
(or starts at entry 1 if the file doesn't exist yet), and returns the next
batch's entries — already extended past the batch size if the entry right
after the cutoff is a merge continuation of the last entry in the batch, so
you never need to worry about stopping mid-merge (Step 3) yourself.

## Step 2 — Classify each entry

### 2a. Letter entries
Most entries have a header matching the convention in CLAUDE.md:
`<sender> to/au/a la <recipient> (<date>, <place>)`, e.g.
`Germigny to Henri III (8 dec 1579, pera)`. These become Letter objects.

### 2b. Non-letter annotations
Some top-level entries are editorial glosses, not letters — e.g. entry 1 in
`fr16143.md`: `[when he refers to Aymar pash, he means Semsi Ahmet Pasha,
premier vizier]`. These don't parse as sender/recipient/date. **Do not**
create a Letter object for them. Still count them toward the batch, and
list them under `skippedAnnotations` in your run report so nothing silently
disappears.

## Step 3 — Merge same-physical-letter entries

Many entries are the *same physical letter* transcribed twice: once as read
encoded, once deciphered — or a flagged duplicate pass. Recognize these by
header language immediately following a letter entry, e.g.: "dechifre de la
precedente", "deciphered letter of the above", "decipher of beginning of
previous letter", "duplicate of the above", "deciphered copy". When an
entry matches this pattern and its sender/recipient/date line up with (or
plausibly continue) the immediately preceding letter entry:

- **Do not** create a new Letter object.
- Fold its content into the existing letter: append its lettered points
  into that letter's `notes` (Step 4), extend `entryNumbers` with its
  outline number, and extend `pages` to cover the fuller folio range.
- If the entry being merged falls in a *new* batch run and its target
  letter was already finalized in a previous run, load that letter object
  from the existing JSON and update it in place — don't duplicate it.

## Step 4 — Build each Letter object

```json
{
  "entryNumbers": [2, 3],
  "title": "Jacques de Germigny to Henri III (8 dec 1579, Pera)",
  "authors": ["Jacques de Germigny"],
  "recipients": ["Henri III"],
  "date": "1579-12-08",
  "dateDisplay": "8 December 1579",
  "fromLocation": "Pera",
  "fromLocationInferred": false,
  "toLocation": "France",
  "toLocationInferred": true,
  "pages": "2r-8r",
  "significant": false,
  "status": "converted",
  "editorialMarkers": [],
  "summary": "Germigny reports on his audiences with Ahmet Pasha and Semsi Pasha, relays the Duke of Naxos's and Wallachia's dealings with the crown, and forwards Mehmet Pasha's mission to France with the Capitulations.",
  "notes": [
    {
      "summary": "Germigny's cultivation of Semsi Pasha as a channel of influence at the Porte, and Semsi Pasha's favorable disposition toward France.",
      "fullText": "\"En somme sire j'y esté [scay] contrement et de prendre par ailleurs pour la bien du service du vre mate en ceste porte...\" (2v) [praise of Semsi Pasha.]",
      "pages": "2r-4r",
      "tags": [
        {"name": "Semsi Pasha", "type": "person"},
        {"name": "Ahmet Pasha", "type": "person"},
        {"name": "capitulations", "type": "tag"}
      ]
    },
    {
      "summary": "Court news relayed via the Porte: the Duke of Naxos's and the Prince of Wallachia's outreach to Henri III, and Mehmet Pasha's departure for France.",
      "fullText": null,
      "pages": "2r-2v",
      "tags": [
        {"name": "Duke of Naxos", "type": "person"},
        {"name": "Wallachia", "type": "location"},
        {"name": "Mehmet Pasha", "type": "person"}
      ]
    }
  ]
}
```

Field notes:

- **`authors` / `recipients`**: arrays (almost always length 1). Normalize
  recurring names to one consistent full form across the whole JSON file
  (always "Jacques de Germigny", never sometimes "Germigny" / sometimes
  "Jacques de Germigny") — the python loader matches these strings against
  the DB, so consistency here avoids spurious duplicate Person nodes. Do
  the same for recurring places and named figures in `tags`.
- **`date`**: ISO `YYYY-MM-DD` when fully known; truncate to `YYYY-MM` or
  `YYYY` if the day or month is missing or illegible. `dateDisplay` always
  keeps the raw written form.
- **`fromLocation`** / **`fromLocationInferred`**: usually stated in the
  header (e.g. "pera") — use it as written and set
  `fromLocationInferred: false`. When it's missing, infer it and set
  `fromLocationInferred: true`, preferring the most specific grounded
  source, in this order:
  1. **Context from the same document series**: if this author has a
     known fixed post elsewhere in the entries you've already converted
     from this file (e.g. Germigny is resident ambassador at Pera/
     Constantinople throughout `fr16143.md`), use that post. This is
     tighter than realm-level guessing because it's grounded in the
     document series itself, not just outside knowledge.
  2. **General historical knowledge of the sender**, capped at
     **realm/country level only** — e.g. a letter from "le Roy" (the
     king) to Germigny gets `fromLocation: "France"`, not a guessed city,
     for the same itinerant-court reason described under `toLocation`
     below.
  3. If neither gives a reasonable answer, leave `fromLocation` and
     `fromLocationInferred` both `null` rather than guessing.
- **`toLocation`** / **`toLocationInferred`**: if the note text explicitly
  states a delivery location, use it and set `toLocationInferred: false`.
  Otherwise, infer the recipient's **realm/country only** from general
  historical knowledge of who they are — e.g. any letter to Henri III or
  Catherine de Medici gets `toLocation: "France"` — and set
  `toLocationInferred: true`. Do **not** guess a specific city or palace
  (e.g. "Paris", "Blois"): the French court was itinerant and pinning a
  precise stop to a given date is real historical research, not a safe
  inference, so leave it at the country level. `toLocationInferred` exists
  because this is background knowledge rather than something drawn from
  the primary source — keep it distinguishable from `fromLocation`, dates,
  and other fields that come straight from the letter's text, in keeping
  with this archive's general practice of tracking what's cited vs.
  assumed. If the recipient's realm genuinely can't be inferred (e.g. an
  unidentified addressee), leave both `toLocation` and `toLocationInferred`
  `null`.
- **`pages`**: folio citation range as a string, e.g. `"2r"` or `"2r-8r"`,
  covering every folio cited across the merged entries. See **Folio
  notation** below — the source notes use `a`/`b` and `r`/`v`
  interchangeably; normalize to `r`/`v` in the JSON.
- **`significant`**: `true` if the entry is flagged with `*****` in the
  source.
- **`status`**: `"converted"` for normally-readable entries; `"unread"` if
  the entry is `[not read]` or `[completely encrypted]` with no usable
  content; `"partial"` if some sub-points are readable and others are
  marked encoded/illegible.
- **`editorialMarkers`**: collect verbatim bracketed research-state markers
  from the entry — `[return to this letter]`, `[not read]`, `[completely
  encrypted]`, `[look for these letters]`, etc. — so open threads in the
  `.md` stay visible in the JSON rather than being silently resolved. Per
  CLAUDE.md, never resolve or drop these yourself.

### Folio notation

The correct notation for a folio side is **`r`** (recto) / **`v`** (verso).
The source `.md` files use this inconsistently — sometimes `r`/`v`,
sometimes `a`/`b` (`a` = recto, `b` = verso). Wherever a folio citation in
the source uses `a`/`b`, convert it to `r`/`v` in the JSON: `2a` → `2r`,
`16b` → `16v`, `2a-6a` → `2r-6r`. This applies to every folio citation you
emit — `pages` fields (Letter and Note level) and the folio citation
appended after a quote in `fullText` (e.g. `(2b)` → `(2v)`; this is your
citation apparatus, not part of the verbatim quoted text, so normalizing
it doesn't violate the "never alter a quote" rule). If a citation has no
side letter at all (e.g. a bare folio number, or a digitization "screen"
index like `(172a) (screen 349)` — only normalize the `172a`, leave
`screen 349` untouched), leave it without one rather than guessing recto
or verso.

## Step 5 — Build each Note

A letter's lettered sub-points (`a.`, `b.`, `c.`...) are raw material, not
1:1 notes. Group them by shared topic into **1–5 broad notes** — most
letters will collapse to a single note; only split when sub-points cover
genuinely distinct subjects (e.g. "negotiations over the Habsburg-Ottoman
truce" vs. "the death of Semsi Pasha and succession at court" within the
same letter).

- **`summary`**: your synthesis of what that thematic cluster of
  sub-points covers, in English, citing enough specificity to be useful
  standalone.
- **`fullText`**: verbatim original-language quotations from the source
  that belong to this note (concatenated with the sub-point's folio
  citation preserved inline, as in the source). `null` if the note is pure
  paraphrase with no quoted passage. Never translate or paraphrase inside
  a quote. Preserve `[?]`, `[word?]`, `<encoded>...</encoded>`, `[encoded]`
  exactly as written — these mark unresolved transcription/decoding state.
- **`pages`**: folio range this note's sub-points come from (may be
  narrower than the letter's full range). Normalize to `r`/`v` per
  **Folio notation** above.
- **`tags`**: array of `{"name": ..., "type": ...}`, `type` ∈ `"person"`,
  `"location"`, `"event"`, `"tag"` (`"tag"` for non-proper-noun topics like
  "capitulations", "Ottoman fleet", "Habsburg-Ottoman peace", "corsairs").
  This is a best-effort guess for the interactive python loader to confirm
  against the DB, not a final resolution — when unsure between `"tag"` and
  `"event"`, prefer `"tag"`.

## Step 6 — Write output

Assemble the Letter objects you built into the batch contract shape (see
**Pipeline** above) and run `merge.py <contract.json>`. It handles:

- Creating `json-notes/<shelfmark>.json` with the `source` block on first
  run (written once, identical for every letter — never repeated per
  letter) if the file doesn't exist yet.
- Appending `newLetters` and splicing `updatedLetters` into the existing
  `letters[]` in place (matched by shared `entryNumbers`), leaving every
  other existing letter object untouched.
- Validating the result is well-formed and schema-conformant before
  writing anything — a failed validation writes nothing, so fix the
  contract and rerun.

## Step 7 — Report progress

`merge.py` prints this for you from the contract — outline entries
processed this run, Letter objects created vs. updated, skipped
annotations, entries flagged `"unread"`/`"partial"`, and the remaining
count (e.g. "62 of 130 entries converted; 68 remain (entries 63–130)").
Relay its output to the user rather than re-deriving it.
