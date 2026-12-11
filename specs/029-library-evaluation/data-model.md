# Data model: Library evaluation

Everything is Markdown; the completeness check (`tools/eval_register_check.py`) reads it.

## Register (`register.md`)

One table, one row per candidate, written before the first measurement.

| Field | Meaning |
|---|---|
| `id` | short stable name, also the record's file name (`records/<id>.md`) |
| `area` | one of: tracking, calibration, ball, identity, body, gait, physics, rendering, export, data, image-ai |
| `own` | the own component it competes with (tool or module path) |
| `baseline` | existing measuring tool and scenes, or the smallest new measurement |
| `measure` | the deciding measure |
| `threshold` | what counts as clearly better (default from research R2, or tighter with a reason) |
| `group` | `A` no card, `B` card, `C` rented card or paid service |
| `licence` | licence as known from the research |
| `licence_cost` | expected cost or action to get the right licence; `unknown` allowed, empty not |
| `state` | `registered`, `measuring`, `decided`, `not runnable`, `blocked: <reason>` |

Rules: an id appears once; `threshold` is never empty; no row has state "skipped"; a licence is never a reason for any state.

## Evaluation record (`records/<id>.md`)

Sections in this order:

1. **Candidate**: source URL, pinned version/commit, checkpoint, environment path under `data/work/eval/`.
2. **Question**: own component and the deciding measure (copied from the register).
3. **Method**: tool and scenes/players, command lines, anything new that had to be measured.
4. **Results**: a table with own and candidate numbers on the same inputs, per scene and per camera case; noise statement.
5. **Migration cost**: files and tests to change, dependencies added (count, size, memory).
6. **Decision**: `ADOPT`, `COMPLEMENT` or `KEEP OWN`, or `NOT RUNNABLE` / `BLOCKED`, with the reason and any trade-off.
7. **Licence**: type, what it forbids for our intended use, cost or action.

## Summary (`summary.md`)

- **Decision table**: id, own component, decision, one line of numeric evidence, dependencies added, licence, state.
- **Licence ledger**: one row per winner (ADOPT or COMPLEMENT): licence as read from the licence files, what it forbids, what to do or
  buy, cost.
- **Dependency count**: external dependencies today, and after adopting all winners.

## State transitions of a candidate

`registered` → `measuring` → `decided`; or `registered` → `blocked: …` → `measuring` → `decided`; or any → `not runnable`.
