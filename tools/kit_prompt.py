"""The prompt of a team's kit sheet (tools/kit_sheet.py): the facts of the team (TEAMS.json) as text for the image AI."""

SLEEVES = ("short", "long")


def sleeves_of(team):
    """Sleeve length of a team's shirt from its facts (`sleeves` in TEAMS.json): short unless it says long."""
    value = (team or {}).get("sleeves")
    if value is None:
        return "short"
    if value not in SLEEVES:
        raise ValueError(f"sleeves must be one of {SLEEVES}, not {value!r}")
    return value


def prompt_for(team):
    """Prompt (English) for the kit sheet of a team from its facts (colours, back lettering). The shirt number is missing on purpose: the viewer prints it on per player."""
    text = "; ".join(team.get("backText") or [])
    back_print = (f'The back of the shirt carries only the text "{text}" in small letters across the upper back, nothing else.' if text
                  else "The back of the shirt is completely plain: no number, no name, no text, no logo, no print of any kind, even if the input images show a number.")
    front = team.get("front") or "plain: no number and no text; at most a tiny club crest on the left chest"
    # long sleeves spread out to the sides: hanging down they would reach the rows in which shirt_shape reads the torso
    shirt = ("the long-sleeved shirt twice, seen from the front on the left and from the back on the right, laid flat with the sleeves "
             "stretched out to the sides at a gentle downward slant, each sleeve complete down to its cuff" if sleeves_of(team) == "long"
             else "the short-sleeved shirt twice, seen from the front on the left and from the back on the right, laid flat with the sleeves spread out")
    return "\n".join([
        "The input images are photographs of one youth football player from the front, the back and both sides.",
        "Create ONE sharp, clean product sheet of only the team's playing kit: every garment drawn separately, laid out in a tidy grid with generous empty space between the items, "
        "on a plain light grey background, evenly lit from the front, like a catalogue flat-lay. No person, no mannequin, no body, no hands, no feet, no boots, no shadows on the floor, no labels or captions.",
        f"Layout, top to bottom: (1) {shirt}; "
        "(2) the shorts twice, front on the left and back on the right; (3) the pair of socks, each sock shown fully flat and complete from the top band to the toe. "
        "Do not draw any undershirt, gloves or boots.",
        f"Kit: {team['shirt']} shirt, {team['shorts']} shorts, {team['socks']} socks. The front of the shirt is {front}. {back_print}",
        "Copy exactly from the input images: the exact colours, the collar and its trim, sleeve cuffs and stripes, hem, the shorts' waistband and side stripes, the sock bands, "
        "every logo and crest. Do not invent patterns, text or logos that are not visible in the input. Render each item crisp with clean edges.",
        "Each garment is perfectly flat and evenly lit: no folds, no wrinkles, no shading or gradients across the fabric, no specks, no labels or tags.",
        "Output only the image.",
    ])
