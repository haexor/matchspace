"""Access to the offline pipeline's pure functions in tools/ for the laptop-side roles (calibration, fusion, evaluation, enrolment).
Units never call this: they must not depend on tools/."""
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"


def use_tools():
    """Puts tools/ on the import path (tools is a folder of scripts, not a package) and returns it."""
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    return TOOLS
