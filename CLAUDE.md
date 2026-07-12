# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

This is a historical research notes archive, designed to transition traditional historical notes into a json format in order to rapidly write the unstructured text into a structured format in order to write them into a neo4j database. The notes are based on early modern French diplomatic correspondence held at the Bibliothèque nationale de France (BNF), taken while reading manuscript collections (fonds français, "FR ####").

Each file in `bnf-notes/` corresponds to one BNF manuscript shelfmark and contains an
outline summarizing the letters/documents in that manuscript in folio order. The
current file, `bnf-notes/fr16143.md`, covers BNF Fr. 16143: correspondence of Jacques
de Germigny (French ambassador at the Ottoman Porte in Constantinople) with Henri III
and Catherine de Medici, c. 1579–1584.

The `.gitignore` is a generic Python template and is not currently load-bearing (no
Python code exists in the repo); don't infer a Python toolchain from its presence.

## Note-taking conventions used in bnf-notes/*.md

This folder stores the original notes from the BNF manuscripts, which are being gradually converted into a structured format.

When adding to or editing these notes, follow the existing conventions so the corpus
stays internally consistent:

- **Outline structure**: tab-indented, numbered top-level entries (one per letter or
  document), with lettered sub-points (`a.`, `b.`, ...) summarizing the document's
  content in the order it appears.
- **Entry header**: sender "to"/"au"/"a la" recipient, date, and place, e.g.
  `Germigny to Henri III (8 dec 1579, pera)`.
- **Folio citations**: every point cites the folio/page it comes from in parentheses,
  e.g. `(2a)`, `(8a-8b)`. Preserve this citation style for any new entries — it's how
  claims get traced back to the source.
- **Original-language quotations**: transcribed French/Italian passages are kept
  verbatim in quotes rather than translated, with uncertain readings marked inline
  as `[?]` or `[word?]`.
- **Editorial markers**: bracketed asides note research state, e.g. `[return to this
  letter]`, `[not read]`, `[completely encrypted]`, `[look for these letters]`. Ciphered
  passages that have been transcribed but not yet decoded are wrapped in
  `<encoded>...</encoded>` or marked `[encoded]`. Keep using these markers rather than
  silently resolving or omitting uncertainty — the notes intentionally track what is
  still unread/undeciphered so future passes know where to pick up.
- Asterisks (`*****`) before an entry flag it as especially significant.

## Directory of json-notes/*.json

This is the location of the structured JSON files that are being generated from the notes in `bnf-notes/`. Each JSON file corresponds to a manuscript and contains structured data extracted from the notes. This is used to facilitate the transition from unstructured notes to a Neo4j graph database. A python script in the root directory is used to write the JSON files into the Neo4j database.

Conversion from `bnf-notes/<shelfmark>.md` to `json-notes/<shelfmark>.json` is done in
batches via the `bnf-letters-to-json` skill (`.claude/skills/bnf-letters-to-json/SKILL.md`),
which documents the JSON schema (Letter/Note/tags) in detail.

## Neo4j Database Structure.

# Core structural rules for generating node lookups, mutations, and query properties.

- Label: Person
  Primary_Key: uuid
  Indexes: ["uuid", "name"]
  Properties: ["uuid", "birthYear", "deathYear", "name", "personid", "photo", "info", "imgSource", "imageSource"]

- Label: Location
  Primary_Key: uuid
  Indexes: ["uuid", "name"]
  Properties: ["lat", "long", "locationid", "tickText", "uuid", "name", "fillCircle", "fill_circle"]

- Label: Letter
  Primary_Key: uuid
  Indexes: ["uuid", "title", "date", "title,summary,fullText"]
  Properties: ["photoSource", "uuid", "parentSource", "recipient", "author", "photoImages", "writtenIn", "pages", "date", "sourceid", "title", "isMFD", "authors_string", "deliveredTo", "url", "digitized", "summary", "imagesUrls", "dateReceived", "other_citations", "recipients_string"]

- Label: Note
  Primary_Key: uuid
  Indexes: ["uuid"]
  Properties: ["photoSource", "fullText", "uuid", "page", "volume", "summary", "photoImages", "source"]

- Label: Event
  Primary_Key: uuid
  Indexes: ["uuid", "name", "yearStart", "yearEnd"]
  Properties: ["uuid", "unique", "yearStart", "eventid", "name", "yearEnd", "info", "dateState"]

- Label: Tag
  Primary_Key: uuid
  Indexes: ["uuid", "name"]
  Properties: ["uuid", "unique", "name", "tagid", "info"]

- Label: Source
  Primary_Key: uuid
  Indexes: ["uuid", "name", "title"]
  Properties: ["uuid", "digitized", "title", "url", "mssid", "name", "info", "sourceid", "publisher", "dedication", "volumes", "edition", "author", "date", "summary"]

- Label: Archive
  Primary_Key: uuid
  Indexes: ["uuid", "name"]
  Properties: ["uuid", "unique", "name", "archiveid"]

- Label: Publisher
  Primary_Key: uuid
  Indexes: ["uuid", "name"]
  Properties: ["uuid", "name", "publisherid", "info", "url", "placeUuid", "place"]

- Label: Embassy
  Primary_Key: None
  Indexes: ["yearStart", "yearEnd"]
  Properties: ["uuid", "type", "to", "yearEnd", "yearStart", "from", "info", "extraSource", "dateEnd", "dateStart", "ambInfo"]

- Label: Manuscript
  Primary_Key: None
  Indexes: []
  Properties: ["uuid", "digitized", "title", "url", "mssid", "name", "info", "sourceid", "author", "summary", "date"]

- Label: Book
  Primary_Key: None
  Indexes: []
  Properties: ["uuid", "publisher", "dedication", "volumes", "edition", "author", "url", "date", "sourceid", "title", "summary", "name", "digitized"]

- Label: Primary
  Primary_Key: None
  Indexes: []
  Properties: ["photoSource", "uuid", "parentSource", "recipient", "author", "photoImages", "writtenIn", "pages", "date", "sourceid", "title", "isMFD", "authors_string", "deliveredTo", "url", "digitized", "summary", "imagesUrls", "dateReceived", "other_citations", "recipients_string"]

- Label: Title
  Primary_Key: None
  Indexes: []
  Properties: ["uuid", "name", "sovereign", "titleid", "info"]

- Label: Genre
  Primary_Key: None
  Indexes: []
  Properties: ["uuid", "description", "name"]

### Strict Relationship Matrix (Directional: From → To)

| From      | Relationship       | To        |
| --------- | ------------------ | --------- |
| Location  | APPOINTED_DIPLOMAT | Embassy   |
| Archive   | ARCHIVED_IN        | Location  |
| Person    | AS_LEADER_TO       | Embassy   |
| Title     | BELONGS_TO         | Location  |
| Person    | CHILD_OF           | Person    |
| Embassy   | CITATION           | Source    |
| Letter    | CITATION           | Source    |
| Person    | CLIENT_OF          | Person    |
| Person    | CONFERED_TITLE     | Title     |
| Letter    | DELIVERED_TO       | Location  |
| Person    | ENTOURAGE          | Embassy   |
| Letter    | EXISTS_IN          | Source    |
| Event     | HAPPENED_IN        | Location  |
| Location  | LOCATED_IN         | Location  |
| Person    | MENTIONED_IN       | Note      |
| Location  | MENTIONED_IN       | Note      |
| Event     | MENTIONED_IN       | Note      |
| Tag       | MENTIONED_IN       | Note      |
| Note      | NOTED_IN           | Source    |
| Note      | NOTED_IN           | Letter    |
| Location  | PRODUCED_LETTER    | Letter    |
| Source    | PUBLISHED_BY       | Publisher |
| Publisher | PUBLISHED_IN       | Location  |
| Letter    | SENT_TO            | Person    |
| Person    | SPOUSE_OF          | Person    |
| Source    | STORED_IN          | Archive   |
| Location  | TIME_TO_TRAVEL_TO  | Location  |
| Embassy   | TO_LOCATION        | Location  |
| Person    | WROTE              | Source    |
| Person    | WROTE              | Letter    |

This table shows which node types each relationship connects (directional: From → To).

## Working in this repo

- Treat existing note files as a research log: prefer appending/extending over
  rewriting, and preserve open editorial markers (`[return to this letter]`, etc.)
  unless you are the one resolving them.
- New manuscript files should follow the `bnf-notes/<shelfmark>.md` naming pattern
  used by `fr16143.md`.
