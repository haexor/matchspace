# Research: Library evaluation

Decisions that fix how the evaluation runs. The candidate facts themselves are in [research-report-de.md](research-report-de.md); they are
inferences from documentation and papers, not measurements.

## R1 Candidate environments

- **Decision**: each candidate gets its own virtual environment (or container/Node install) under `data/work/eval/<candidate>/`,
  created with the candidate's own documented install, with its version, commit and model checkpoint hashes written into the record.
- **Rationale**: the owner wants as few dependencies as possible, and several candidates pull conflicting torch/transformers versions
  (the 2026-11-28 comparison already kept RF-DETR and SAHI out of the project environment). The environment is disposable.
- **Alternatives**: one shared "eval" environment (rejected: conflicts); the project environment (rejected: SC-004, FR-005).

## R2 What counts as "clearly better" (default thresholds, written per candidate in the register)

- **Noise floor**: differences of one to two points of coverage, purity or similar on two scenes are noise (README, 2026-11-28). A gain
  must exceed the noise floor of the measure, and must hold on at least two scenes, to count.
- **Default thresholds**: perception measures (coverage, purity, identity switches, ball contacts): at least +3 points or at least 30 %
  fewer identity switches, with no other of these measures worse by more than 1 point. Body and gait measures: the existing report's
  numbers (joint violations, contact slip, planted share) improve by at least a quarter of the remaining gap to the target of the
  feature that set it. Data converters and metrics: same output within the tolerance of the measure, and fewer lines or fewer
  special cases in the own code. Rendering: no visible change in the frame-by-frame comparison, or a change the owner judges better,
  and all viewer tests pass. Image AI and textures: the project's own judge and cost per game; invented detail counts against.
- **Tie rule**: when own and candidate are equal within noise, the decision is keep own ("as few dependencies as possible").
- **Rationale**: thresholds are fixed per candidate before measuring (FR-002) so the result cannot move the goalpost. The register may
  tighten them per candidate with a reason; it may not loosen them after measuring.

## R3 Order of work

1. Register with thresholds for all candidates (card-free).
2. Group A (no card), cheapest first: data converters and metrics; trackers and track linking on stored detections; calibration
   references against the line check; web engine upgrade and post-processing in a throwaway worktree; asset compression; sky maps;
   export route.
3. Group B (card): after the owner says the card is free.
4. Group C (rented card or paid service): only with an approved limit.
5. Summary, licence ledger, dependency count, completeness check.

## R4 Where candidate measurements could not be run

- **Decision**: a candidate that cannot run gets a record "not runnable" with the reason and the attempts (FR-008); one that needs the
  card, a rented card or a budget gets the state "blocked: <what unblocks it>". Neither is dropped.

## R5 Licences

- **Decision**: licence and expected cost are recorded in the register from the research when the candidate is registered; they are
  re-read from the licence files only for the winners, in the ledger. Nothing is filtered by licence (FR-003).

## R6 Veo and provider data

- **Decision**: unchanged project rule: only as a second opinion, flagged in the record (FR-009). Public benchmark data (SoccerTrack v2,
  Metrica sample) may serve as an external benchmark where its ground truth is its own.

## R7 Engine and package changes

- **Decision**: three.js, post-processing libraries and asset tools are evaluated in a throwaway worktree `.worktrees/029-eval-web`
  created from this branch and deleted when the records are written; the evidence (test output, screenshots, diff stat) goes into the
  records. This keeps `web/package.json` on this branch unchanged (SC-004).
