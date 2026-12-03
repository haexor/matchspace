# Hardware reference for live capture

The reference build of the camera units and of the equipment around them, as it stood when feature 024 was planned. Nothing here is
code. **Every price and part below is an estimate** from the planning conversations; check them when buying. The edge board is not
decided: the board evaluation (`docs/adr/0004-edge-board-choice.md`, task T028) chooses it from measurements.

The rule behind the build is FR-001 and FR-002: no mains power, no cable, and nothing on the pitch. Units stand outside the touchlines
and goal lines on masts of up to 5 m.

## One capture unit

| Part | Reference | Why |
|---|---|---|
| Camera | UVC USB 3 camera, Arducam B0589 (AR0822 sensor): 3840 x 2160 at 30 frames/s in MJPEG only, rolling shutter, exposure 1 to 66 ms, no manual white balance | Two are on hand. MJPEG is the only 4K mode, and the recorder copies it unchanged. |
| Lens | M12 lens, 8 to 11 mm focal length | Sets the pixels per metre at distance. At about 76 m, 4K gives roughly 37 to 53 px per metre (*estimate*): a player 65 to 95 px tall, the ball 8 to 12 px. A longer lens is the fallback if the evaluation shows the ball is lost. |
| Edge board | Open: Jetson Orin Nano Super 8 GB (about 399 USD, since July 2026) or an RK3588-class board (Radxa Rock, Banana Pi) | Decided by the evaluation (SC-006: at least 10 analysis frames/s for 90 minutes without throttling). |
| Storage | NVMe SSD, 512 GB | One match is about 150 to 250 GB per camera (*estimate*). |
| Battery | USB-C PD power bank or DC battery, 74 to 99 Wh | See below. |
| Mast | Light telescopic mast, 5 m, with guy lines and a pan head | Must stay still: wind sway shows up as calibration drift (FR-010). |
| Housing | Weatherproof box, passive cooling first | Daylight matches, so shade matters more than rain. Temperature is part of the board evaluation. |

### Battery size

A match with set-up and the end flash takes about 2.5 hours. At 15 to 20 W (camera, board and SSD) that is 38 to 50 Wh. The reference
battery has twice that energy, 74 to 99 Wh, to cover the usable share of the cells, conversion losses and cold. The upper figure also
keeps the pack below the 100 Wh limit that applies to carrying batteries on an aircraft. A unit that reports under 20 % battery gets a
warning in the operator console (data-model.md, Health record).

## Around the units

| Part | Reference | Why |
|---|---|---|
| Local router | Travel router with its own battery, placed outside the pitch | Carries only the units' results, crops and the time service over the local network (FR-005). Nothing leaves it during a match except to the laptop. |
| Laptop | The operator's laptop, on the sideline outside the pitch | Time server, fusion and the uplink. Needs enough battery for the match. |
| Mobile uplink | A mobile router with a SIM, at the laptop | Sends the small live scene to the server (about 1 Mbit/s). |
| Spare | A second battery per unit, spare cables, cable ties, a weight or pegs for the mast | Set-up and a changed battery must fit the 30 minutes of SC-001. |

Pilot budget set by the owner: about 1000 EUR for two units, on top of the two cameras already owned.

## Enrolment area

Personal avatars (spec story 3) need each player to be photographed once before the match. This area has its **own equipment**, separate
from the match units, and stands beside the pitch (FR-001 and FR-002 apply to it as well):

- cameras of the owner's choice, on a tripod or held,
- a plain backdrop and diffuse light (no hard shadows across the face or the shirt),
- a battery for the camera or laptop, and the laptop that runs the enrolment page.

Photo requirements of the avatar build (confirmed in task T068):

- the person is at least 1080 px high in the photo,
- one photo from the front and one from the back, the shirt number readable in the back photo,
- arms slightly away from the body so that the sides of the shirt and the arms are visible.

Players are often minors. Enrolment needs a consent; raw images are deleted once the avatar is built (at the latest after 7 days).
