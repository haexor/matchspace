# ADR 0001: Shirt numbers without third-party data

**Status**: accepted

**Date**: 2026-11-23

**Reference**: [specs/001-shirt-numbers](../../specs/001-shirt-numbers/spec.md)

## Context

The players in a scene should wear their real shirt number and keep one identity throughout the scene.
So far, numbers and identities came from Veo. With our own cameras there is no Veo data any more.
The recordings show minors; images of them must not leave the machine.

> Note (2026-11-28): "images must not leave the machine" was the reasoning for this decision, not a
> project-wide requirement. The owner confirmed that no "everything local" rule exists; the image AI of
> [feature 011](../../specs/011-player-appearance/spec.md) sends crops to an external service by design.

Off-the-shelf text recognition (TrOCR) read only about 4 of 16 backs correctly in the preliminary test. The digits in the
video are only about 8–20 pixels tall.

## Decision

1. **Own reader, local**: A small convolutional network reads crops of the back (100 classes: no number,
   1–99). It runs on the own machine (GPU or CPU) and calls no external service.
2. **Training without third-party data**: It is trained on artificially drawn backs in random colours,
   fonts and degradations. Front views from our own videos also serve as examples for "no number".
   Veo's numbers feed neither into the training nor into the assignment.
3. **Veo only as a reference**: A separate checking tool (`tools/jersey_eval.py`) compares finished scenes
   with Veo's numbers. The evaluation imports no Veo code when running without Veo.
4. **Better unknown than wrong**: A number is only assigned for a clear reading repeated over time.
   Two players of a team never wear the same number at the same time.
5. **No images, no names**:
   - Crops stay in memory or, on explicit request, under `data/work/`.
   - The cache and the viewer receive only probabilities and numbers.
   - An optional squad contains only numbers.

## Consequences

- **With own cameras**: The method works without adaptation; a higher resolution improves
  legibility.
- **Model**: `models/jersey-digits.pt` has to be trained once (repeatable with a fixed seed);
  it is not checked in.
- **Accuracy**: It depends on how well artificial backs represent the real ones. If that is not enough,
  the following come next, in this order:
  1. Self-training on very confident readings of our own;
  2. a small number of backs labelled locally by hand.

  Both work without Veo.
- **Far away and from the front**: Players who are far away or seen only from the front stay without a number.

## Rejected alternatives

- **General text recognition (TrOCR)**: too weak at this digit size, large and slow.
- **External services**: Images of minors would leave the machine.
- **Training on Veo numbers**: The reader would depend on Veo, and the measurement would no longer be independent.
- **Third-party shirt number datasets**: Licence unclear, different image quality, download required.
