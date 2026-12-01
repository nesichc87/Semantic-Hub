"""Admin settings stored in the database.

Only known keys with a default value are allowed; a value must have the
type of its default. For now there is one setting: whether users may
propose sources (off by default).
"""

from typing import Any

from sqlalchemy import Engine
from sqlalchemy.orm import sessionmaker

from app.auth.models import Setting


USER_PROPOSALS = "user_proposals_enabled"

DEFAULTS: dict[str, Any] = {
    USER_PROPOSALS: False,
}


class SettingsStore:

    def __init__(self, engine: Engine):
        self._sessions = sessionmaker(engine, expire_on_commit=False)

    def get(self, key: str) -> Any:
        _check_key(key)
        with self._sessions() as session:
            row = session.get(Setting, key)
            return row.value if row is not None else DEFAULTS[key]

    def set(self, key: str, value: Any) -> None:
        _check_key(key)
        default = DEFAULTS[key]
        # Exact type: True is an int in Python, but 1 must not pass as a bool.
        if type(value) is not type(default):
            raise ValueError(
                f"Setting '{key}' needs a value of type {type(default).__name__}"
            )
        with self._sessions.begin() as session:
            row = session.get(Setting, key)
            if row is None:
                session.add(Setting(key=key, value=value))
            else:
                row.value = value

    def user_proposals_enabled(self) -> bool:
        return self.get(USER_PROPOSALS)


def _check_key(key: str) -> None:
    if key not in DEFAULTS:
        raise ValueError(f"Unknown setting: {key}")