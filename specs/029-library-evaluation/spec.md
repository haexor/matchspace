# Feature Specification: Library evaluation

**Feature Branch**: `029-library-evaluation`

**Created**: 2026-12-11

**Status**: Draft

**Input**: User description: "Measure external libraries, models and tools against our own code before adopting any of them." Raised on
2026-12-11 after a web research across six areas (tracking and calibration, 3D pose and avatars, physics and simulation, web rendering
and export, similar projects and data, image AI and photorealism). The owner's concern: "wir versuchen zu sehr, das Rad neu zu
erfinden". The owner's two rules for the follow-up: (1) every candidate is checked in concrete tests with our existing code, and only
adopted if it is really better and the migration really pays off; as few external dependencies as possible. (2) Licences stay on the
radar but play no role in the evaluation: test EVERYTHING, and buy the matching licence at the end for the winners.

## Background

MatchSpace consists of about 166 tool scripts (tracking, calibration, ball, body, gait, kit and faces, collision, cloth, fidelity) and a
Nuxt viewer on three.js. The research listed external projects that might replace or improve parts of it. It did not run any of them on
our data. Its verdicts (replace, complement, keep own, inspiration, later) are inferences from documentation and papers, not
measurements, and several rest on secondary sources.

Two facts already known when this feature starts:

- **Detection has been measured before.** On 2026-11-28 `detector_bench.py` compared YOLO11m, YOLO26m, SAHI tiles and RF-DETR on
  scenes 705 and 722 (README, "Detector comparison"): RF-DETR with tiles was about level with YOLO26m but produced more tracks per
  player and found the ball worse; whole-lens RF-DETR and the larger sizes were not better. So detection is not re-run; only ideas that
  were not tried are added.
- **The graphics card is occupied.** The laptop's 8 GB card is held almost completely by an unrelated language-model server that the
  owner runs. Measurements that need the card wait until the owner frees it.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - One register, rules fixed before measuring (Priority: P1)

The owner opens one register that lists every candidate, the own component it competes with, the measurement that will decide, the
number that counts as "clearly better", the licence and its likely cost, and the state of the evaluation. The decision rule of each
candidate is written down before its first measurement.

**Why this priority**: Without a fixed yardstick, an evaluation drifts toward whatever result is at hand, and "worth migrating" turns
into a feeling. Everything else in this feature reads from this register.

**Independent Test**: Open the register before any measurement has run. Every candidate has a competing own component, an existing
measuring tool (or a stated reason none exists), a threshold and a licence entry. No candidate is excluded for its licence.

**Acceptance Scenarios**:

1. **Given** the research candidate list, **When** the register is built, **Then** every candidate appears exactly once with its own
   component, baseline tool, deciding measure, threshold, licence and expected licence cost, and no entry is marked as skipped because of
   a licence.
2. **Given** a candidate for which no measuring tool exists yet, **When** it is registered, **Then** the register names the smallest
   new measurement needed and reuses existing tools for everything else.
3. **Given** a candidate that is already covered by an earlier measurement (RF-DETR, SAHI tiles, YOLO26), **When** it is registered,
   **Then** it links the earlier result and lists only the untried variants as new work.

---

### User Story 2 - Cheap evaluations that need no graphics card (Priority: P1)

Candidates that replace plumbing rather than perception are measured first, because they are cheap and can run now: data converters
and standard metrics, tracker and track-linking baselines on the stored detections, the three.js upgrade on the unchanged scene code,
asset compression, and calibration references against the line check. Each record shows own result against candidate result on the same
inputs.

**Why this priority**: These give the first real answers to "are we reinventing the wheel" at low cost, and they do not depend on the
occupied card.

**Independent Test**: Take one candidate of this group (for example the data converter). Run it and the own tool on the same input and
compare outputs on the agreed measure. The record states whether the candidate matches or beats the own code and what migrating would
cost in changed files and added dependencies.

**Acceptance Scenarios**:

1. **Given** the Metrica sample data, **When** the candidate converter and `convert_metrica.py` both produce tracking positions,
   **Then** the record reports the differences (positions, frame rate, coordinate frame, missing data) and the decision follows the
   rule written in the register.
2. **Given** the stored detections of scenes 705 and 722, **When** each tracker candidate is run next to `track_players.py`, **Then**
   coverage, purity and identity switches are reported in the same table form as the 2026-11-28 detector comparison.
3. **Given** the viewer on its present renderer, **When** the engine upgrade is applied in the evaluation branch, **Then** the record
   states whether the existing viewer tests pass, which scene features visibly change (compared frame by frame against the present
   viewer), and how many of the files with custom shader hooks needed changes.
4. **Given** a candidate that does not run, **When** its evaluation ends, **Then** the record says "not runnable" with the reason and what
   was tried, and the candidate is not silently dropped.

---

### User Story 3 - Perception, body and image-AI candidates on the graphics card (Priority: P2)

Once the card is free, the candidates that need it are measured against our own results on the same scenes: new detection and tracking
ideas not yet tried, ball candidate generators, person masks, world-grounded pose alternatives on distant small players, child body
models, motion refinement ideas against the foot and gait code, image-AI models against the present winner, texture super-resolution on
far crops, relighting and light estimation, and mask models for the kit.

**Why this priority**: This is where the largest quality gains or the largest wasted effort sit, but it cannot start until the card is
available.

**Independent Test**: Take one candidate (for example a pose model). Run it and the own SAM 3D Body pipeline on the same close and far
players and compare the body measures the project already has (joint-range violations, foot contact, gait measures, fidelity against the
video).

**Acceptance Scenarios**:

1. **Given** the card is free, **When** a candidate pose method is run on the scenes with distant players, **Then** the record reports
   the existing body, gait and fidelity measures for it next to ours, split by player distance.
2. **Given** an image-AI candidate, **When** it is run in the existing image-AI benchmark, **Then** it is scored on the same crops and
   criteria as the current winner, with cost per game.
3. **Given** a candidate that uses Veo or provider data as ground truth, **When** it is evaluated, **Then** that data is used only as a
   second opinion and the record says so.
4. **Given** a candidate that does not fit into 8 GB, **When** it is registered, **Then** it is moved to the rented-card group (story 4)
   or marked as not locally testable, with the memory it needs.

---

### User Story 4 - Candidates that need a rented card or paid service (Priority: P3)

Candidates that need far more than 8 GB, or exist only as paid services (video-to-video rendering for hero clips, large relighting or
video-restoration models), are measured on a rented card or a hosted service, on a small fixed set of short clips.

**Why this priority**: They address the hero-clip use case and not the interactive viewer; their cost and effort are higher, so they go
last, and only after the owner agrees to the spend.

**Independent Test**: Take one candidate. Run it on the fixed clip set and judge the result by the same fidelity measures against the
video plus a side-by-side viewing by the owner. The record lists the cost per clip.

**Acceptance Scenarios**:

1. **Given** the owner approved a spending limit, **When** a candidate is run on a rented card, **Then** the record gives the measured
   cost and run time per clip and stays inside the limit.
2. **Given** no spending limit has been approved, **When** the group is reached, **Then** the candidates stay "not measured, awaiting
   budget" and nothing is spent.

---

### User Story 5 - Decisions, dependency cost and licence ledger (Priority: P1)

For every candidate, one evaluation record ends in a decision (adopt, complement, keep own) with the reason, and a short summary table
shows all decisions at once. The summary has a separate licence ledger for the winners: licence type, whether the licence allows our
intended use, and the likely cost or action to get the right one.

**Why this priority**: This is the deliverable. It turns the research into a decided list, and it keeps the licence question on the
radar without letting it bias the measurements.

**Independent Test**: Read the summary table alone. Every row has a decision, the measured evidence (one line with numbers), the added
dependency count and the licence column, and the licence ledger lists every winner.

**Acceptance Scenarios**:

1. **Given** all evaluations are finished, **When** the summary is read, **Then** each candidate has a decision and one line of evidence
   with numbers, and a candidate with no measurement says why.
2. **Given** a candidate wins on one measure and loses on another, **When** it is decided, **Then** the record states the trade-off and
   which measure the register's rule gave priority.
3. **Given** a winner with a restrictive licence, **When** the ledger is written, **Then** it records what use the licence forbids, what
   it would take to license it, and any cost, without changing the decision.
4. **Given** this feature is finished, **When** the project environment and the viewer's dependency files are checked, **Then** they
   contain no candidate; adoption is a separate follow-up feature per winner.

---

### Edge Cases

- A difference of one or two points between own and candidate on two scenes is noise (the 2026-11-28 comparison says so). Such a result
  is "no clear difference" and is decided as keep own unless more scenes are measured.
- A candidate is better on the far-away panorama but worse on close scenes, or the other way round. The record reports both and the
  decision names which camera case it applies to.
- A candidate produces output that looks better but invents detail. For image and texture candidates, the owner's rule "AI images are
  used unchanged" and "nothing is invented from nothing" applies; the record flags invented detail separately from fidelity.
- A candidate needs Veo, provider data or any metadata as truth. That is not allowed as a source of truth; it may serve as a second
  opinion only.
- A candidate pulls in a conflicting set of dependencies. It runs in its own environment and never in the project environment.
- A candidate is a drop-in that wins by a small margin but adds a heavy dependency. The register's rule weighs the margin against the
  dependency cost; "as few dependencies as possible" decides ties.
- The measurement itself is unreliable for a candidate (the baseline tool cannot see the difference). The record says so and names what
  would be needed, instead of reporting a false tie.
- The card stays occupied for a long time. Cheap evaluations are finished and reported; card-dependent ones stay open and are listed.
- A candidate's repository or model disappears or changes during the evaluation. The record pins the exact version that was measured.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The feature MUST produce a candidate register listing every candidate from the research with: the own component it
  competes with, the existing measuring tool (or the smallest new measurement), the deciding measure, the threshold for "clearly
  better", the licence, the expected licence cost, and the evaluation state.
- **FR-002**: The decision rule (measure and threshold) of a candidate MUST be written down before its first measurement and MUST NOT
  be changed afterwards without a recorded reason.
- **FR-003**: No candidate MAY be skipped, ranked down or excluded because of its licence. Licence and cost MUST be recorded per
  candidate and handled only for the winners at the end.
- **FR-004**: Every measurement MUST use the project's existing measuring tools and scenes as the baseline (the detector comparison, the
  image-AI benchmark, the fidelity measures, the gait and contact measures, the ball, jersey and look evaluations, the viewer's frame
  time), and add a new measurement only where none exists.
- **FR-005**: Every candidate MUST run in its own environment. No candidate MAY be installed into the project environment or added to
  the project's dependency files during this feature.
- **FR-006**: Every evaluation record MUST state: what was measured, on which scenes and players, own result against candidate result,
  the pinned candidate version, the effort of migrating (files changed, tests to adapt) and the dependency cost (packages added, size,
  memory), and a decision (adopt, complement, keep own) with the reason.
- **FR-007**: An ADOPT decision MUST require a measured improvement over the own code that exceeds the register's threshold and a migration
  cost the record judges worth it. A COMPLEMENT decision MUST require either that improvement or a measured capability absent from the own
  code that is worth its migration cost. A benchmark that only reports results is not such a capability. When the own code is equal or
  better, or the difference is within noise, the decision MUST be KEEP OWN.
- **FR-008**: A candidate that cannot be run MUST get a record with the reason and what was tried, never a silent omission.
- **FR-009**: Veo data, provider data or other metadata MUST NOT serve as ground truth in any measurement; where used, it is a second
  opinion and the record says so.
- **FR-010**: Candidates that need the graphics card MUST be scheduled for when the owner has freed it; the feature MUST NOT stop or
  change the process that occupies it.
- **FR-011**: Candidates that need a rented card or a paid service MUST NOT run before the owner has approved a spending limit.
- **FR-012**: The feature MUST produce one summary table (decision, one line of numeric evidence, dependencies added, licence, state)
  and a licence ledger for all winners (what the licence forbids, what it would take to license, cost).
- **FR-013**: Where a candidate changes viewer behaviour, the evaluation MUST compare the rendered result frame by frame against the
  present viewer on the same scenes and report visible differences.
- **FR-014**: The feature MUST NOT adopt any candidate. Adoption of each winner MUST be a separate follow-up feature.
- **FR-015**: Earlier measurements (the 2026-11-28 detector comparison) MUST be linked and reused, not repeated; only variants not yet
  tried are measured.

### Key Entities

- **Candidate**: an external library, model or tool from the research, with source, pinned version, licence and the own component it
  competes with.
- **Register entry**: the candidate plus its baseline tool, deciding measure, threshold, expected licence cost and evaluation state.
- **Evaluation record**: the measurements, scenes, own and candidate results, migration effort, dependency cost, trade-offs and
  decision of one candidate.
- **Summary table and licence ledger**: the one-page view of all decisions and the licence situation of the winners.
- **Evaluation group**: cheap without the card, needs the card, needs a rented card or paid service.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100 % of the candidates from the research appear in the register before the first measurement, each with a written
  threshold, and 0 are excluded for licence reasons.
- **SC-002**: 100 % of the candidates have an evaluation record with a decision by the end of the feature, or a record that names the
  blocker (card occupied, budget not approved, not runnable) and what would unblock it.
- **SC-003**: Every candidate that is measured has own and candidate numbers on the same scenes in its record, and at least the
  cheap group (story 2) is fully decided without the graphics card.
- **SC-004**: After the feature, the project environment and the viewer's dependency files contain 0 candidates, and each candidate
  ran in its own environment.
- **SC-005**: Every "adopt" or "complement" decision shows a measured gain above the register's threshold and a stated migration cost;
  every "keep own" decision shows either the own code being equal or better or a difference within the stated noise.
- **SC-006**: The owner can read the summary table in under 10 minutes and name, for every own component, whether it stays, gets
  complemented or gets replaced, and why.
- **SC-007**: The licence ledger covers 100 % of the winners with what the licence forbids and what it would take to license them.
- **SC-008**: The number of external dependencies the project would have after adopting all winners is stated, next to the number
  today, so the owner can see the dependency cost of the whole programme.

## Assumptions

- The scenes of the earlier detector comparison (705 and 722 of the Veo panorama), the near-camera scenes and the Metrica sample data
  are available on the owner's machine and are the evaluation material. Where a candidate needs more scenes to separate signal from
  noise, more existing scenes are used.
- The existing measuring tools are trusted as the yardstick. Where one cannot see a difference, that is itself reported.
- The owner frees the graphics card for the card-dependent groups; until then those candidates stay open. This feature does not touch
  the process that occupies the card.
- A rented card or paid service is used only after the owner sets a spending limit; the default is no spend.
- The decision rules weigh quality first, then migration effort, then dependency cost; "as few dependencies as possible" breaks ties.
- Candidate results on adult professional footage in papers are not taken as evidence for youth matches; only our own scenes count.
- Hosted image-AI services are acceptable for evaluation (the project has no "all local" requirement).
- Research notes behind the candidate list are kept as source material for the register; their licence statements are re-checked from
  the licence files only for the winners, at the end.
