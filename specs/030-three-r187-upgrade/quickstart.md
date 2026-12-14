# Quickstart: Three r187 Upgrade

Validation guide; run in the Nix devShell (Node only exists there). Details of the files: [data-model.md](data-model.md); the tool: [contracts/blind-compare.md](contracts/blind-compare.md).

## 1. Web checks on the new version

```sh
nix develop --command bash -c 'cd web && pnpm install && pnpm test && pnpm typecheck && pnpm lint && pnpm generate'
```
Expected: all pass, at least 575 tests, no console warning about removed or deprecated three features (`viewer_shot.py` prints console problems).

## 2. Builds, shots, numbers (do not read the numbers yet)

Build `main` and this branch into two folders, then render the same scene, time, camera and zoom with each (`viewer_shot.py --build OLD|NEW`, grain and cloth off for stills; `--clip` for clips) and
run `fidelity_report.py` against the old baseline. Leave the Nix devShell before running these measurement commands. Write the numbers into `data/work/blind-030/numbers.json` without opening it.

## 3. Blind set

```sh
.venv/bin/python tools/blind_compare.py build data/work/blind-030/manifest.json data/work/blind-030
```
Hand `data/work/blind-030/blind/index.html` to the owner. Nothing is said about the pairs.

## 4. Verdicts and reveal

```sh
.venv/bin/python tools/blind_compare.py reveal data/work/blind-030 VERDICTS.json --numbers data/work/blind-030/numbers.json
```
Expected: verdicts per change, then numbers, then control answers.

## 5. Frame time and dependencies

```sh
.venv/bin/python tools/viewer_shot.py veo-szene-nah-ki OUT.png --prime --headed --no-vsync --frame-time --windows 5 --build OLD
.venv/bin/python tools/viewer_shot.py veo-szene-nah-ki OUT.png --prime --headed --no-vsync --frame-time --windows 5 --build NEW
git diff main -- web/package.json web/pnpm-lock.yaml requirements-test.txt flake.nix flake.lock
```
Expected: new frame time within +10 % of old; the dependency diff holds only the two three version lines and their lock entries.
