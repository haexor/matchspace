# Plan: Feature 014 – English Interface

## Summary

A mechanical rename along [contracts/names.md](contracts/names.md): command line, identifiers, file names,
keys and values, free text in data. No algorithm changes. One new tool, `tools/migrate_names.py`, brings
existing local data to the new names.

## Technical context

- Python 3 tools in `tools/` (flat modules), `unittest` suite in `tests/`
  (`python -m unittest discover -s tests -t .`), viewer in `web/` (plain JavaScript).
- 32 tools use `argparse`, 22 read `sys.argv` themselves; four places dispatch sub-commands by string.
- Three `argparse.Namespace(...)` constructions outside the parsers (`looks_ki.py`, two tests) use the
  attribute names and change together with the parsers.

## Constitution check

| Principle | Effect on this feature |
|---|---|
| Conventional Commits, breaking changes marked | the rename is one `refactor!` commit with a `BREAKING CHANGE` footer that points to the contract |
| Tests with behaviour changes, in separate files | behaviour does not change; tests are adapted to the names only. The migration is new behaviour and gets `tests/test_migrate_names.py` |
| Mechanical changes apart from behaviour changes | the fix of the image-AI report (it overwrote stored stars on load) is its own commit |
| 500-line boundary | no file grows; the three files over 500 lines are the subject of the next feature |
| No absolute paths, no secrets | the migration takes its folders as arguments; `.env` is neither read nor changed |
| graphify first for new named artefacts | one new module (`migrate_names.py`); consulted: no existing migration or rename helper |
| Minimal change | no aliases, no compatibility layer; the migration is one script without a framework |

## Approach

1. **Names by scope, not by text.** `ki`, `neu`, `von`, `bis`, `rand`, `links`, `probe` and `modell` are parts
   of English words and of other names; every rename is made at the argparse definition, the attribute
   accesses of that parser's namespace, and the listed string comparisons, never by a blind replace.
2. **Clusters with disjoint files**, all following the one contract:
   image AI (`photo_ai*`, `bench_server`, `photo_candidates`, `kit_*`, `team_*`), looks (`veo_looks`,
   `looks_*`, `avatar_*`, `boot_look`; `looks_ki.py` becomes `looks_ai.py`), scene, pose and tracking,
   ball and checks, identity and review (plus the two URL parameters and the one key the viewer reads),
   documentation.
3. **Migration** (`tools/migrate_names.py ROOT… [--apply] [--rename-folders]`): one function per block of the
   contract (scene folder, per-scene work files, candidate folder, AI folder, comparison folder, team-text
   folder, ledgers). Each returns the list of planned changes; `--apply` executes them. Renames never
   overwrite an existing target; JSON is rewritten through a temporary file and `os.replace`.
4. **Report page**: reads `stars.json` before it writes, so a browser without stored state cannot empty the
   file.

## Verification

- Suite green with names adapted only (FR-010).
- Scanner over `tools/` and `tests/` for every German name of the contract (SC-001).
- `--help` or usage of every tool (SC-002).
- Migration dry run and apply on a copy of the real local data; second run empty; viewer screenshot of a
  migrated scene equals the one before; `photo_ai.py plan` on the migrated folders reports nothing to
  generate (SC-003, US3).
