# Quickstart

1. `.venv/bin/python -m unittest discover -s tests -t .` passes without a GPU, models or footage.
2. Set up the models as described in `docs/photoreal-models.md`.
3. Write a scene file as described in [contracts/build.md](contracts/build.md) and run `tools/figures/build.py`.
4. Look at `<player>/view/` of a near and a far player. The player stays in the middle and at the same size.
5. Run a second scene of the same match. The printed list names the known players. Look at the pictures of each pair side by side.
6. Compare the line per player in `logs/observations.log`: readings, readings of other persons, distance of the hip from the path.
