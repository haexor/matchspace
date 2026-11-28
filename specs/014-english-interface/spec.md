# Feature 014: English Interface

**Status**: implemented and verified
**Reference**: owner decision of 2026-11-28 ("everything in code and documentation in English"),
[contracts/names.md](contracts/names.md) (the complete rename map)

## Background

Comments, docstrings, console messages and documentation are English. The names people type and the names that
live in data are not: 66 command-line flags, 16 positional arguments and 13 sub-commands are German, 22 tools
print German placeholders in their usage lines, and German words are file names (`kosten.jsonl`, `hinten.png`),
JSON keys and values (`"kind": "bild"`, view names, team labels), rule names and notes written into scene data.

## Goal

Every name in code and data is English, with one English name per concept across all tools. Existing local
data keeps working after one migration run.

## Non-goals

- The texts and page names of the viewer. They move into message catalogues (German and English) with the
  frontend rebuild, which is a separate feature.
- No change to algorithms, thresholds or the meaning of any option.
- Scene folders that the user named (`veo-szene-…`) are user data: the migration renames them only on request.

## User stories

### US1: English commands (P1)

Whoever runs a tool types English flags, sub-commands and placeholders, and the same word means the same thing
in every tool.

**Independent test**: `--help` of every tool shows no German name; the commands of the README run as written.

1. **Given** any tool, **when** it is started with `--help` or without arguments, **then** flags, sub-commands
   and usage placeholders are English.
2. **Given** two tools that take the same thing (an output folder, a camera file, a cost limit), **when** their
   options are compared, **then** the name is the same.
3. **Given** an old German flag, **when** it is passed, **then** the tool rejects it (no silent aliases).

### US2: English names in data (P1)

Whoever opens a scene folder, a work folder or a ledger reads English file names, keys and values.

**Independent test**: a scene computed from scratch contains no German file name, key or enumerated value.

1. **Given** a fresh run of the image-AI step, **when** it ends, **then** the views are `back.png`, `front.png`,
   `left.png`, `right.png` and the ledger is `costs.jsonl` with `kind` `image`.
2. **Given** a scene computed with own tracking, **when** `meta.json` is read, **then** `source.ownTracking` is
   `true` and no tool decides anything from the wording of a note.

### US3: Existing data keeps working (P1)

Whoever has scenes and work folders from before the rename runs one command and continues.

**Independent test**: after the migration of a copy of a real scene and work folder, the viewer shows the scene
unchanged and a dry run of the image-AI step reports every existing view as present (nothing to pay again).

1. **Given** old data, **when** the migration runs without its apply switch, **then** it lists every rename and
   rewrite and changes nothing.
2. **Given** old data, **when** it runs with the apply switch, **then** file names, keys and values follow
   [contracts/names.md](contracts/names.md); a second run finds nothing to do.
3. **Given** a ledger with old entries, **when** the price of a model is estimated after the migration,
   **then** the old entries count as before.

## Requirements

- **FR-001**: No tool accepts or prints a German flag, positional name, sub-command, choice or usage
  placeholder. The names are those of [contracts/names.md](contracts/names.md).
- **FR-002**: No German identifier remains in `tools/` and `tests/` (functions, parameters, attributes,
  constants, module names).
- **FR-003**: File names, folder names, JSON keys and enumerated values that tools write are English, as
  listed in the contract.
- **FR-004**: Free text that tools write into data (notes, sources) is English, and no code branches on such
  text: the own-tracking marker becomes the field `source.ownTracking`.
- **FR-005**: Texts that tools send to the browser (review tool answers, the image-AI report) are English.
- **FR-006**: `tools/migrate_names.py` migrates scene folders, work folders, candidate and AI folders, ledgers
  and the comparison folder; without its apply switch it only reports; it is idempotent; it never deletes data.
- **FR-007**: The migration is covered by tests on synthetic folders for every block of the contract.
- **FR-008**: README, guides and the specs 001 to 005 quote the new names.
- **FR-009**: The two URL parameters with German names become `far` and `spot`.
- **FR-010**: Behaviour is unchanged: the test suite passes with the names adapted and nothing else, and a
  scene computed before and after the rename differs only in the renamed names and translated notes.

## Success criteria

- **SC-001**: A scan of `tools/` and `tests/` for the German names of the contract finds none.
- **SC-002**: Every tool starts with `--help` (or prints its usage) without error.
- **SC-003**: The migration of a copy of the real local data ends without error, and a second run reports
  nothing to do.
- **SC-004**: The image-AI report keeps its stars: opening the migrated report does not overwrite `stars.json`.

## Assumptions

- This is a breaking change for everyone who has scripts or bookmarks with the old names; there are no
  aliases, because two names per option would keep the German ones alive.
- Team names in a match description are the user's own text and are not translated; only the defaults that
  the converters write change.
