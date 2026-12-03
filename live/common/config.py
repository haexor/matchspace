"""Settings from the LIVE_* environment variables. Secrets are never printed and never read from files inside a repository."""
import os
from dataclasses import dataclass, field
from pathlib import Path


class ConfigError(ValueError):
    pass


_NAMES = {
    "operator_key": "LIVE_OPERATOR_KEY",
    "unit_key": "LIVE_UNIT_KEY",
    "relay_url": "LIVE_RELAY_URL",
    "relay_data": "LIVE_RELAY_DATA",
    "relay_port": "LIVE_RELAY_PORT",
    "max_viewers": "LIVE_MAX_VIEWERS",
}


@dataclass
class Config:
    operator_key: str | None = field(default=None, repr=False)
    unit_key: str | None = field(default=None, repr=False)
    relay_url: str | None = None
    relay_data: str | None = None
    relay_port: int | None = None
    max_viewers: int = 500

    def require(self, name):
        """Returns the setting or raises ConfigError that names the environment variable."""
        value = getattr(self, name)
        if value is None:
            raise ConfigError(f"{_NAMES[name]} is not set")
        return value

    def __str__(self):
        shown = {}
        for name in _NAMES:
            value = getattr(self, name)
            if name.endswith("_key"):
                value = "<set>" if value else None
            elif name == "relay_url" and isinstance(value, str):
                scheme, separator, rest = value.partition("://")
                if separator and "@" in rest:
                    value = f"{scheme}://***@{rest.rsplit('@', 1)[1]}"
            shown[name] = value
        return f"Config({shown})"

    __repr__ = __str__


def _number(env, name, default):
    text = env.get(name, "")
    if text == "":
        return default
    try:
        return int(text)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number") from None


def load_config(env=None):
    """Reads the settings from env (default: os.environ); empty values count as unset."""
    env = os.environ if env is None else env
    text = lambda name: env.get(name) or None
    return Config(
        operator_key=text("LIVE_OPERATOR_KEY"),
        unit_key=text("LIVE_UNIT_KEY"),
        relay_url=text("LIVE_RELAY_URL"),
        relay_data=text("LIVE_RELAY_DATA"),
        relay_port=_number(env, "LIVE_RELAY_PORT", None),
        max_viewers=_number(env, "LIVE_MAX_VIEWERS", 500),
    )


def read_secret_file(path):
    """Reads a secret from a file outside any git work tree; a file inside one could end up in a commit, so it is refused."""
    path = Path(path).resolve()
    for folder in path.parents:
        if (folder / ".git").exists():
            raise ConfigError("secrets are not read from files inside a repository")
    return path.read_text(encoding="utf-8").strip()
