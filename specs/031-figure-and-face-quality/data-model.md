# Data Model: Figure and Face Quality

No stored data of the product changes. The feature's own records:

## Gallery shot
`id` (`g-<scene>-<player>-<distance>-<pose>`), `scene`, `player`, `distance` (D0 wide, D1 broadcast, D2 close, D2n neutral whole body, D3 face front, D3q face three-quarter), `pose` (standing | moving), `time` or `range`, `quality` (high | standard | low),
`query` (extra viewer parameters), `pixels` (measured player height and head height in the render), `file` (under `data/work/figure-face-031/gallery/`, never in git). Shots come only from the shot list in `gallery.py`.

## Weakness
`id` (`W<nn>`), `title`, `seen_in` (gallery shot ids), `distances` (which of D0, D1, D2, D2n, D3 and D3q it shows at), `cause` and `place_of_cause` (video resolution | figure | texture | light | render), `expected_gain`
(low | medium | high), `effort` (low | medium | high), `judging` (blind verdict, never a number), `owner_mark` (seen | not seen | different, with the owner's words), `status` (open | step planned | fixed | dropped | left open),
`rank`.

## Step
`id` (`S<nn>`), `weakness` (one or more `W` ids), `switch` (the query or quality switch that turns it on and off), `change` (files touched), `gates` (fidelity colour, frame time, pose/contact checks, tests, console),
`round` (blind set path under `data/work/`), `controls` (their answers), `verdicts` (counts of new better / old better / no difference per distance), `decision` (ships | dropped | reworked), `numbers` (revealed
after the verdicts: fidelity delta, frame time, changed pixels).

## Verdict
As in feature 030: per pair `a` | `b` | `none` and an optional note, stored in the round folder's `verdicts.json` by `tools/blind_compare.py serve`; the key is in `key.json` outside the served folder.

## Open weakness
A weakness that remains at the end: `id`, `reason` (for example "video resolution at D0"), `what_would_fix_it` (a closer or second camera, a new asset), `distance`.

Relations: a Weakness is answered by zero or more Steps; a Step has one blind Round with Verdicts; an Open weakness is a Weakness whose status is "left open".
