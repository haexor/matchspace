# Tasks: Feature 014 – English Interface

- [x] T001 Contract `contracts/names.md` complete (command line, data, URL parameters)
- [x] T002 [P] Image AI: `photo_ai.py`, `photo_ai_bench.py`, `bench_server.py`, `photo_candidates.py`,
      `kit_sheet.py`, `kit_player.py`, `team_detect.py`, `team_text.py` and their tests
- [x] T003 [P] Looks: `veo_looks.py`, `looks_*.py` (`looks_ki.py` → `looks_ai.py`), `avatar_*.py`,
      `boot_look.py` and their tests
- [x] T004 [P] Scene, pose and tracking tools and their tests; `source.ownTracking`; default team names and
      labels
- [x] T005 [P] Ball, analysis, detector comparison and check tools and their tests; rule names
- [x] T006 [P] Identity and review tools and their tests; English server texts; `far` and `spot`;
      `looks.fromPhoto` keys in the viewer
- [x] T007 [P] `tools/migrate_names.py` with `tests/test_migrate_names.py`
- [x] T008 Image-AI report reads `stars.json` before writing
- [x] T009 [P] README, guides and specs 001 to 005 quote the new names
- [x] T010 Scanner for leftover German names; `--help` of every tool
- [x] T011 Migration on a copy of the real data; viewer comparison; price estimate unchanged

Verification (2026-11-28): suite 709 tests green; migration applied to a copy of the real local data (284 renames,
67 rewrites, no conflict) and a second run found nothing; the image-AI plan on the migrated folders reports all
53 views present and none new (as before); the viewer renders a migrated scene pixel-identical to the original.
Not done here: the command-line check found `ball_outlook.py`, `ground_motion.py`, `motion_clips.py`,
`no_veo_check.py`, `synth_poses.py` and `track_limits.py` failing on missing arguments or data without
printing usage (unchanged behaviour, none of them uses argparse).
