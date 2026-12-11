"""Optional inventory path for one compile.

A normal compile leaves this unset, and thickness lookups read
``data/semanophores/all.json``. The old-edition specimen sets it to
``font/contrast/old_inventory.json`` for the duration of its compile.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

_PATH: ContextVar[Path | None] = ContextVar("jcz_inventory_path", default=None)


def inventory_path() -> Path | None:
    return _PATH.get()


@contextmanager
def use_inventory(path: Path | None):
    token = _PATH.set(path)
    try:
        yield
    finally:
        _PATH.reset(token)
