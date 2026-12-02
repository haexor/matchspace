"""The template preset a team wears (`teams.<team>.figure` in a scene's meta.json; tools/kit_sheet.py --figure)."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import atomic_write  # noqa: E402


def check_preset(preset):
    """Exits listing the presets when `preset` is unknown."""
    import template_preset
    known = template_preset.load()["presets"]
    if preset not in known:
        sys.exit(f"unknown preset {preset}; presets: {', '.join(known)}")


def set_figure(scene_dir, team, preset):
    """Enter the body preset of the template figure for a team (teams.TEAM.figure in meta.json); exits listing the presets when it is unknown."""
    check_preset(preset)
    meta_path = Path(scene_dir) / "meta.json"
    meta = json.loads(meta_path.read_text())
    if team not in meta.get("teams", {}):
        sys.exit(f"{meta_path}: no team {team}; teams: {', '.join(meta.get('teams', {}))}")
    meta["teams"][team]["figure"] = preset
    atomic_write.write_json(meta_path, meta, trailing_newline=True, indent=2, ensure_ascii=False)
    print(f"{team}: wears the template preset {preset}")
    listing = Path(__file__).resolve().parent.parent / "web" / "models" / "player" / "presets.json"
    try:
        built = json.loads(listing.read_text()).get("built", {})
    except (OSError, ValueError):
        built = {}
    if preset not in built:
        print(f"warning: {preset} is not built (tools/template_build.py {preset}); the viewer shows the default preset until it is", file=sys.stderr)
