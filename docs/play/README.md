# Controlling a player (preview)

`/play?match=SCENE&player=own-6` (viewer at http://127.0.0.1:8765, see the README) shows a player in his outfit on the pitch of the scene and lets him run on his own. The T-pose with all layers (body, clothing) is in `/player?...&tpose=1` (the link "Steuern" (Control) leads here, "T-Haltung ansehen" (View T-pose) leads back).

## Controls

| Key | Effect |
|---|---|
| W A S D (or arrow keys) | run, relative to the camera (W runs away from the viewer) |
| Shift | sprint (costs breath, the bar at the bottom left shows it) |
| Space | jump |
| E | shoot (ball in viewing direction if it is within reach) |
| Drag mouse, wheel | rotate camera, distance |

The ball rolls, slows down and is carried in front of the foot while running; how tightly depends on the player's dribbling.

## Structure

- `web/app/lib/play/profile.ts`: FIFA-style ratings per player (0 to 99: pace, acceleration, agility, jumping, stamina, dribbling, tackling, shooting, passing) and the conversion into physical quantities (top speed, acceleration, turn rate, jump height, sprint duration, shot speed, ball control). The conversion is continuous and monotonic. Today all players have the same values (70, which is about 26 km/h top speed); later they will be stored per player in the scene (`entities[].profile.ratings` in `meta.json`) and everyone will move differently. Tackling and passing are set up but still have no effect (there are no opponents and no teammates to control yet).
- `web/app/lib/play/movement.ts`: pure calculation without graphics: accelerating and braking, turning, sprint with stamina, jump with gravity, simple ball.
- `web/app/lib/play/runner.ts`: running animation: step phase, speed and airborne fraction produce the joint points that the avatar otherwise gets from the body poses of the scene (`avatar.setPose`). The pelvis is placed so that the lowest foot point touches the ground; trunk lean, arm swing against the legs and knee flexion grow with speed.
- `web/app/pages/play.vue` with `web/app/components/play/` and `web/app/lib/play/play-scene.ts`, `keys.ts`: pitch (`web/app/lib/scene/stadium.js`), camera, input, display.

## Match rating

`tools/player_rating.py SCENE [--write]` measures per player from the paths: distance run, top speed (98th percentile of the smoothed speed), sprints, greatest acceleration, ball contacts (`ballContacts`). From these:

- **Profile values**, as far as measurable: pace (top speed, same scale as `physicsOf`), acceleration, stamina (distance run per minute compared to the others). Dribbling, tackling, shooting and passing cannot be measured yet and stay at the default; they are not guessed.
- **Match rating 1 to 10**: the weighted mean of the distances from the average of all players of the match (in standard deviations) over distance run per minute, top speed, sprints and ball contacts; 6 is average. It therefore says how a player played compared to the rest.

Both need time and comparison players (`MIN_SECONDS` = 30 s of seen time, `MIN_PEERS` = 4). The scenes today are 10 to 25 s long: There only the raw measurements (distance, top speed, sprints) are produced, no values and no rating. It is built for whole matches.

## Goal (far ahead)

A proper football game: players control their character themselves or let it play on its own, and past matches can be replayed, with the values and ratings measured from the real matches. The building blocks for this already exist: measured paths (`tracks.bin`), body poses, clothing (`web/app/lib/scene/garments.js`), movement and profile (this page). Still missing are, among others: several players controlled at the same time or controlled by an AI, tackles, passes, goals and rules, score, and replaying a scene with a player of one's own in it.

## Limits

- The running animation is calculated, not taken from real movements: It looks like running and jumping, but not like a player's individual style.
- No collisions with other players, no rules, no out of play: The player runs up to just behind the touchlines (4 m), and the ball bounces off there.
- The pure logic (profile, movement, runner, keys) has unit tests next to the files (`pnpm -C web test`); the page itself is not tested; the rating calculation is tested in `tests/test_player_rating.py`.
