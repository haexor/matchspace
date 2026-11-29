# Contract: Names (German → English)

This is the complete rename map of feature 014. It is also the migration guide for scripts and bookmarks.

## Decisions

- One English name per concept. Where a tool already had an English name for it, that name wins
  (`--camera`, `--model`, `scene`, `video`).
- `--from`/`--to` are stored as `start`/`end` (`from` is a Python keyword).
- Both former dry-run switches (`--trocken`, `--probe`) become `--dry-run`.
- `--neu` becomes `--redo` (it repeats a step whose result exists).
- A single player is `--player`, a list `--players`.
- Folders get the suffix `_dir` where the bare word would be ambiguous (`ai_dir`, `work_dir`, `match_dir`).
- "own" always means our own team (`own-6`); photos supplied by hand are therefore `--custom` and their cases
  end in `-manual`.
- View names are `back`, `front`, `left`, `right` everywhere: option values, file names, JSON keys, case ids.
- Notes are English free text and carry no meaning for code. The own-tracking marker is the field
  `source.ownTracking: true` in `meta.json`.
- Default team names written by the converters are `Own`, `Opponent`, `Referee` (sample match: `Home`,
  `Away`); labels are `REF` (referee), `GK` (goalkeeper), `T<n>` (unnamed track).
- No aliases for old names.

## Command line

### Flags

| German | English | dest (English) |
| --- | --- | --- |
| `--angriff` | `--attack` | `attack` |
| `--ansichten` | `--views` | `views` |
| `--arbeit` | `--work-dir` | `work_dir` |
| `--aufdruck-behalten` | `--keep-print` | `keep_print` |
| `--aufgabe` | `--task` | `task` |
| `--ausgabe` | `--output` | `output` |
| `--ausrichtung` | `--alignment` | `alignment` |
| `--ausschnitt` | `--crop` | `crop` |
| `--bericht` | `--report` | `report` |
| `--bilder` | `--frames` | `frames` |
| `--bildgroesse` | `--image-size` | `image_size` |
| `--bis` | `--to` | `end` (dest= required) |
| `--breite` | `--width` | `width` |
| `--drehung` | `--rotation` | `rotation` |
| `--eigene` | `--custom` | `custom` |
| `--einzel` | `--single` | `single` |
| `--erlaube` | `--allow` | `allow` |
| `--ersatz` | `--fallback` | `fallback` |
| `--faelle` | `--cases` | `cases` |
| `--faktor` | `--factor` | `factor` |
| `--geraet` | `--device` | `device` |
| `--gewichte` | `--weights` | `weights` |
| `--guete` | `--quality` | `quality` |
| `--hinten` | `--back` | `back` |
| `--hoehe` | `--height` | `height` |
| `--kachel` | `--tile` | `tile` |
| `--kader` | `--squad` | `squad` |
| `--kamera` | `--camera` | `camera` |
| `--kandidaten` | `--candidates` | `candidates` |
| `--ki` | `--ai-dir` | `ai_dir` |
| `--kontrolle` | `--control` | `control` |
| `--lesezeit` | `--read-seconds` | `read_seconds` |
| `--links` | `--left` | `left` |
| `--liste` | `--listing` | `listing` |
| `--maske` | `--mask` | `mask` |
| `--masken` | `--masks` | `masks` |
| `--max-kosten` | `--max-cost` | `max_cost` |
| `--min-hoehe` | `--min-height` | `min_height` |
| `--modell` | `--model` | `model` |
| `--modelle` | `--models` | `models` |
| `--modus` | `--mode` | `mode` |
| `--netz` | `--mesh` | `mesh` |
| `--neu` | `--redo` | `redo` |
| `--ohne-lesen` | `--no-read` | `no_read` |
| `--ohne-ui` | `--no-ui` | `no_ui` |
| `--probe` | `--dry-run` | `dry_run` |
| `--quelle` | `--source` | `source` |
| `--rand` | `--margin` | `margin` |
| `--rechts` | `--right` | `right` |
| `--referenz` | `--reference` | `reference` |
| `--richter` | `--judge` | `judge` |
| `--ruecken` | `--back-text` | `back_text` |
| `--schreiben` | `--write` | `write` |
| `--schwelle` | `--threshold` | `threshold` |
| `--schwellen` | `--thresholds` | `thresholds` |
| `--spieler` | `--player` (single value) / `--players` (nargs `*`) | `player / players` |
| `--szene` | `--scene` | `scene` |
| `--tiefe` | `--depth` | `depth` |
| `--trocken` | `--dry-run` | `dry_run` |
| `--ueberlapp` | `--overlap` | `overlap` |
| `--verbiete` | `--forbid` | `forbid` |
| `--verfahren` | `--method` | `method` |
| `--von` | `--from` | `start` (dest= required, `from` is a keyword) |
| `--vorn` | `--front` | `front` |
| `--warten` | `--wait` | `wait` |
| `--zeit` | `--time` | `time` |

### Positional arguments

| German | English |
| --- | --- |
| `ausgabe` | `output` |
| `basis_spiel` | `base_match` |
| `det` | `detections` |
| `detektionen` | `detections` |
| `hintergrund` | `background` |
| `kamera` | `camera` |
| `kandidaten` | `candidates` |
| `ki` | `ai_dir` |
| `netz` | `mesh` |
| `ordner` | `folder` |
| `out` | `output` |
| `pruefbild` | `check_image` |
| `spielordner` | `match_dir` |
| `szene` | `scene` |
| `szenenordner` | `scene` |
| `veo_ordner` | `veo_dir` |

### Sub-commands, choices and metavars

| German | English |
| --- | --- |
| `erkennen` | `detect` |
| `messen` | `measure` |
| `verschmelzen` | `fuse` |
| `ball-verbinden` | `ball-merge` |
| `modelle` | `models` |
| `vorbereiten` | `prepare` |
| `lauf` | `run` |
| `urteil` | `judge` |
| `kosten` | `costs` |
| `bericht` | `report` |
| `sammeln` | `collect` |
| `vorauswahl` | `preselect` |
| `bewerten` | `rank` |
| `dest="befehl"` | `dest="cmd"` |
| choice `rfdetr-ganz` | `rfdetr-whole` |
| choices `sahi`, `rfdetr`, `person`, `ball`, `free`, `follow`, `fp` | unchanged |
| view values `hinten vorn links rechts` | `back front left right` |
| metavar `'START_S ENDE_S'` | `'START_S END_S'` |
| metavar `('VEO_ORDNER','VEO_ALIGN','START_S')` | `('VEO_DIR','VEO_ALIGN','START_S')` |
| metavar `('VIDEO','DET','KAMERA','HINTERGRUND','SZENENORDNER')` | `('VIDEO','DETECTIONS','CAMERA','BACKGROUND','SCENE_DIR')` |
| metavars `P`, `N`, `PKL` | unchanged |

### Placeholders in usage lines

| German | English |
|---|---|
| ABSCHNITT_DET.json | SEGMENT_DETECTIONS.json |
| ANSICHT(.png), BILD:SPIELER:ANSICHT[:REFERENZ] | VIEW(.png), IMAGE:PLAYER:VIEW[:REFERENCE] |
| ANZAHL | COUNT |
| ARBEIT | WORK_DIR |
| ARGUMENTE / DATEI / WERKZEUG.py | ARGUMENTS / FILE / TOOL.py |
| AUSGABE(.json/.jpg/.npz/.pkl/.png) | OUTPUT(...) |
| AUSGABEORDNER / AUSGABESZENE / AUSGABE_SPIEL / AUSGABE_TEAMS.json | OUTPUT_DIR / OUTPUT_SCENE / OUTPUT_MATCH / OUTPUT_TEAMS.json |
| BASIS_SPIEL | BASE_MATCH |
| BERICHT.json | REPORT.json |
| BILDER_PRO_SEKUNDE / SEKUNDE / ZEIT_S / ENDE_S / MINUTEN | FRAMES_PER_SECOND / SECOND / TIME_S / END_S / MINUTES |
| BILDORDNER | IMAGE_DIR |
| DATUM / KENNUNG | DATE / ID |
| DET, DET.json, DETEKTIONEN.json | DETECTIONS, DETECTIONS.json (already used in appearance, identity_link, jersey_reader) |
| FOTO.png / HANDPUNKTE.json / HINTERGRUND(.png) | PHOTO.png / LANDMARKS.json / BACKGROUND(.png) |
| KADER.json | SQUAD.json |
| KAMERA(.json) | CAMERA(.json) |
| KI_ORDNER | AI_DIR |
| KONTROLLBILD.jpg, PRÜFBILD.jpg (non-ASCII!) | CHECK_IMAGE.jpg |
| MANNSCHAFT(.png) / MODELL / REFERENZ | TEAM(.png) / MODEL / REFERENCE |
| NETZ.pkl / SPIEL.json | MESH.pkl / MATCH.json |
| ORDNER, `DIR` (photo_ai_bench), `ORDNER_von_team_text.py` | FOLDER (jersey_reader already uses `FOLDER`), FOLDER, FOLDER_FROM_team_text.py |
| SPIELER / SPIELORDNER / VEO_ORDNER | PLAYER / MATCH_DIR / VEO_DIR |
| SZENE / SZENENORDNER / SZENE_ORDNER | SCENE / SCENE_DIR / SCENE_DIR |
| SZENENVIDEO / VIDEOSZENE | SCENEVIDEO (already used in appearance, identity_link, jersey_reader) / SCENEVIDEO |
| VIDEO_ODER_HINTERGRUNDBILD | VIDEO_OR_BACKGROUND_IMAGE |
| `veo-szene-...` in examples | data names, see section 5 |

Hand-parsed options follow the same map: `--verbiete`/`--erlaube` → `--forbid`/`--allow`, `--kader` → `--squad`,
`--masken` → `--masks`.

## Data

### View names

| German | English | Used as |
|---|---|---|
| `hinten` | `back` | option values, `<view>.png`, keys of `index.json` and of `looks.fromPhoto` in `meta.json`, case ids (`own-6-back`) |
| `vorn` | `front` | same |
| `links` | `left` | same |
| `rechts` | `right` | same |

### Files and folders

| German | Proposed English |
| --- | --- |
| `kosten.jsonl` | `costs.jsonl` |
| `bericht.html` | `report.html` |
| `sterne.json` and HTTP route `/sterne` | `stars.json`, `/stars` |
| `uebersicht.png` | `overview.png` |
| `spiel.json` (own-match description; the path is a CLI argument, never hard-coded) | `match.json` |
| `tracks.bin.vor-fill` (`<tracks file>` + `.vor-fill`) | `tracks.bin.pre-fill` |
| `poses.vor-fill/` | `poses.pre-fill/` |
| `hinten.png` | `back.png` |
| `vorn.png` | `front.png` |
| `links.png` | `left.png` |
| `rechts.png` | `right.png` |
| `eingabe/` (bench input crops) | `inputs/` |
| `ergebnis/` (bench results) | `results/` |
| `-eigen` suffix of bench case ids (`f"{player}-{view}-eigen"`, hand-made photos) | `-manual` |
| `-referenz.png` (reference crop of a manual case) | `-reference.png` |
| `{team}_ruecken.png` | `{team}_back.png` |
| `{team}_einzeln.png` | `{team}_single.png` (or `_samples.png`) |
| `kandidaten/` (work subfolder) | `candidates/` |
| `ki/` (work subfolder) and `ki-bench/` | `ai/` and `ai-bench/` |
| `web/spieler.html` | `web/player.html` |
| `web/spieler.js` | `web/player.js` |
| `web/spielen.html` | `web/play.html` |
| `web/spielen.js` | `web/play.js` |
| `web/models/player/LIZENZ.txt` (untracked, `.gitignore` rule `models/`) | `LICENSE.txt` |

Note: feature 016 (Nuxt frontend) later replaced these four pages and scripts by the routes `/player` and `/play` (`web/app/pages/player.vue`, `web/app/pages/play.vue`); the names `web/player.html`, `web/player.js`, `web/play.html` and `web/play.js` no longer exist.

### Cost ledger `kosten.jsonl` entries

| German | English |
| --- | --- |
| `kind: "bild"` | `"image"` |
| `kind: "urteil"` | `"verdict"` |
| `kind: "kit"` | stays |
| key `bewertet` (judged model) | `judged` |
| `source: "geschätzt"` | `"estimated"` |
| `source: "unbekannt"` | `"unknown"` |
| tests |  |

### Bench report: weights, localStorage, route, judge output

| German | English |
| --- | --- |
| weight keys `zahl, text, ansicht, koerper, farben, identitaet, foto, artefakte, sterne` | `number, text, view, body, colours, identity, photo, artefacts, stars` |
| localStorage `ki-bench-weights`, `ki-bench-stars-<folder>` | `ai-bench-weights`, `ai-bench-stars-<folder>` |
| HTTP route `/sterne` | `/stars` |
| JUDGE prompt asks `"note": short German sentence on the main flaw` | `"note": short English sentence …` |
| `X-Title: MatchSpace Bild-KI-Test` (HTTP header to OpenRouter) | `MatchSpace image AI test` |
| placeholder club names in generated `teams.json`: `SV Musterstadt`, `FC Beispiel` | `SV Sampletown`, `FC Example` |
| `index.json` model value `"gespiegelt"` (mirrored side image) | `"mirrored"` |

### Teams and entity labels in `meta.json` (shown in the viewer UI)

| German | English |
| --- | --- |
| `teams.own.name = "Wir"` | `"Own"` (or drop, see risk 4) |
| `teams.opponent.name = "Gegner"` | `"Opponent"` |
| `teams.referee.name = "Schiedsrichter"` | `"Referee"` |
| `teams.home/away.name = "Heim"/"Gast"` (sample game) | `"Home"`/`"Away"` |
| tests/docs |  |
| `entity.label = "SR"` (referee) | `"REF"` |
| `entity.label = "TW"` (goalkeeper) | `"GK"` |
| `entity.label = "S<n>"` (track name, Spur) | `"T<n>"` |

### `ranking.json` (scene finder)

| German | English |
| --- | --- |
| `szene` | `scene` |
| `punkte` | `points` |
| `fensterStartS` / `fensterS` | `windowStartS` / `windowS` |
| `ballanteilGesamt` / `ballanteil` | `ballShareOverall` / `ballShare` |
| `ballfuehrerHoehePx` | `ballCarrierHeightPx` |
| `nahtanteil` | `seamShare` |
| `beteiligte` | `involved` |
| `moeglicheKontakte` | `possibleContacts` |
| `bilder` | `frames` |
| (`zone` is already English) |  |

### `ball_eval.evaluate()` report and `meets_targets()` keys

| German | English |
| --- | --- |
| `referenz` | `reference` |
| `erkannt` | `detected` |
| `gefunden` | `found` |
| `gefundenAnteil` | `foundShare` |
| `erfunden` | `invented` |
| `erfundenAnteil` | `inventedShare` |
| `erfundenSicherAnteil` | `inventedSureShare` |
| `zeitfehlerMittelBilder` | `timeErrorMeanFrames` |
| `zeitfehlerMittelSekunden` | `timeErrorMeanSeconds` |
| `zeitfehlerVorzeichenBilder` | `timeErrorSignedFrames` |
| `artRichtigAnteil` | `kindCorrectShare` |
| `verpasst` | `missed` |
| `gefunden>=80%` | `found>=80%` |
| `erfunden<=15%` | `invented<=15%` |
| `zeitfehler<=3Bilder` | `timeError<=3frames` |

### Rule/limit names printed by the motion checks (return-dict keys, console)

| German | English |
| --- | --- |
| `Tempo` | `Speed` |
| `Antritt` | `Acceleration` |
| `Sprung` | `Jump` (position jump) |
| `Knochenlänge` | `Bone length` |
| `Boden` | `Ground` |
| `Knie` | `Knee` |
| `Hüfte` | `Hip` |
| `Gleichgewicht` | `Balance` |
| `Hals` | `Neck` |
| `Rumpfdrehung` | `Trunk twist` |
| `Körperdrehung` | `Body turn` |
| `Knochendrehung` | `Bone spin` |
| `Arm im Rumpf` | `Arm in trunk` |
| `Schweben` | `Floating` |
| German | English |
| --- | --- |
| `Rumpfneigung` | `Trunk lean` |
| `Hüfte` | `Hip` |
| `Knie` | `Knee` |
| `Schultergürtel` | `Shoulder girdle` |
| `Oberarm` | `Upper arm` |
| `Ellbogen` | `Elbow` |
| `Kopf` | `Head` |

### Free text in data

Written in English from now on; existing files are rewritten by the migration where the old text is one of the
fixed sentences the tools wrote: `source.notes`, the suffix of `source.name` (`, scene from video second N`),
`poses.source`, `looks.source`, `pitch.texture.note`, `pitch.backdrop.note`, `ballOutlookNote`, `filledNote`,
`reference.note` in `meta.json`; `note` in `analysis.json`, in `<detections>.outlook.json` and in
`veo_align.json`; `model` and `fit.start` in camera files.

`source.notes` containing `eigenes Tracking` becomes `source.ownTracking: true`.

### URL parameters

| German | English |
|---|---|
| `ferne=1` | `far=1` |
| `stelle=N` | `spot=N` |

### Folder names chosen by the user

Not renamed unless the migration is asked to. The documentation uses these English examples:

| German | English |
|---|---|
| `veo-szene-705` | `veo-scene-705` |
| `veo-szene-705-eigen` | `veo-scene-705-own` |
| `veo-szene-nah-ki` | `veo-scene-close-ai` |
| `spiel-2026-11-01` | `match-2026-11-01` |
| suffixes `-koerper`, `-luft`, `-foto`, `-wurf` | `-body`, `-air`, `-photo`, `-throw` |
