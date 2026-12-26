# Research

**Rewrite instead of copy.** The prototype has about 1700 very dense lines. Decision: rewrite each step into named functions and
compare its files with the prototype's. Copying first and cleaning later would put unreadable code into review.

**Files between steps.** The three model environments need different versions of Python, NumPy and PyTorch. Decision: each step is
a process that reads and writes files, as in the prototype. They pin versions that exclude each other.

**A player's own view.** Models trained on ordinary cameras fail in the strongly bent panorama. Decision: a virtual camera at the
place of the real one that turns with the player and keeps them at a constant size. The view is sampled at the rate of the video, the
readings are brought to 25 per second.

**Unseen stretches.** A learned model invents movement that does not fit the place. Decision: motion matching from stretches that
were seen in the same scene, also mirrored, then the solver once more with them.

**High balls.** One camera leaves the distance of a throw open. Decision: throws with air resistance through the raw finds, settled
where they begin and end: on the measured path, at the next throw, at a player or on the grass.

**Figures.** LHM++ gives a figure from two pictures in one run, a short fit against the same two pictures brings back the face and
the print. Alternatives tried locally: mesh with a texture (not photoreal), image AI over each frame (flickers, costs per frame),
video AI (about 5 USD per clip).

**Licences.** LHM++ weights are CC BY-NC 4.0, GVHMR and SMPL-X are for non-commercial research. Use by paying clubs needs
licences or replacements. The steps are separate processes with files between them, so one model can be replaced alone.

**Comparison with the prototype (FR-006).** All three local scenes were built anew, 19 figures each. Figures, movement, ball and page look like
the prototype's. 56 of the 57 figures get the same verdict of the check, ok, with slightly different values (glide by at most 3 points, image
error by at most 0.1). SC-002 is missed by one player: the check reports sliding feet for one of the 11 frames in which they run, above the limit
of 5 % only because they run so little. Their movement differs from the prototype's by 6 mm on average. A figure looks like its pictures: when
the pictures show another kit than the video, the figure wears it too, so goalkeepers need pictures in their own kit.
