# Contract: the cloth switch in the viewer

The pattern follows the camera look of feature 022: an address parameter, a stored choice, the quality level and a switch.

## Address

`cloth=0|1` on the match viewer and the compare page (`web/app/lib/query.ts`; the player page shows single frames, where the cloth has
nothing to move, so it shows the bound kit):
- `cloth=1`: cloth on, where the level offers it.
- `cloth=0`: the bound kit.
- Not given: the stored choice counts, and without a stored choice the level's default.

## Quality level

`QualityEffects.cloth` in `web/app/lib/scene/quality.ts`:

| Level | cloth |
|---|---|
| high | on, all players near enough (offline clips: all players) |
| standard | on, the 12 nearest players |
| low | off, not offered |

## Switch

A switch in the viewer's controls, labelled through i18n:
- `viewer.cloth.label`: "Stoffbewegung" / "Cloth motion";
- `viewer.cloth.unavailable`: shown when the level does not offer it.

The switch applies on selection, with no confirmation, and the page keeps the choice in local storage. If the cloth engine fails to load,
a toast (`viewer.cloth.loadFailed`) says so, the bound kit stays, and the switch turns off.

## Behaviour

| Event | Cloth |
|---|---|
| playing forward | fixed steps at 30 Hz with scene time, at most 3 per frame |
| pause, time unchanged | no step; the kit stays still |
| one frame forward | one frame's worth of steps |
| seek > 0.1 s, any step backwards, playing backwards | reset to the bound place (shown bound in that frame) |
| scene change, player enters or is filled in | reset for that player |
| switch on | reset, then steps |
| switch off | bound kit at once |
| player leaves the simulated set (level of detail) | blends to bound over 0.3 s |

## Hooks for tools

- `window.__clothReport(checkStep)`: runs the cloth report (see [cloth-report.md](cloth-report.md)), with the cloth as `cloth=0|1` of the
  address says (else as the viewer has it).
- `window.__figureCheck(step)`: unchanged signature. With cloth on, it steps the cloth over every frame and measures the cloth-moved
  garments on every `step`-th one.
- On a check page (`check=1`) the figures carry the cloth at every level, also `fx=0`, so both hooks can run with the page's own
  rendering kept light; the page itself moves the cloth only where the level offers it. With the cloth not moving, the shader shows the
  bound kit exactly.
