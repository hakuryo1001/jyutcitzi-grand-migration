"""Buhin database: JSON map of KAGE name → stroke/component string."""

from __future__ import annotations

import json
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
BUHIN_DIR = Path(__file__).resolve().parent / "buhin"
LETTERS_PATH = BUHIN_DIR / "letters.json"
RADICALS_PATH = BUHIN_DIR / "radicals.json"
GENERATED_PATH = BUHIN_DIR / "generated.json"


def letter_name(glyph: str) -> str:
    return f"jcz-L-{glyph}"


def phonetic_name(letters: str) -> str:
    return f"jcz-P-{letters}"


def wrap_name(idc: str, radical: str, letters: str) -> str:
    return f"jcz-W-{idc}-{radical}-{letters}"


class BuhinDB:
    """Merged view of letters + radicals + generated composites."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}
        self.reload()

    def reload(self) -> None:
        self._data.clear()
        for path in (LETTERS_PATH, RADICALS_PATH, GENERATED_PATH):
            if path.exists():
                payload = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(payload, dict):
                    self._data.update({k: v for k, v in payload.items() if v})

    def get(self, name: str) -> str | None:
        return self._data.get(name)

    def __contains__(self, name: str) -> bool:
        return name in self._data

    def push(self, name: str, data: str) -> None:
        self._data[name] = data

    def as_dict(self) -> dict[str, str]:
        return dict(self._data)

    def save_generated(self) -> None:
        BUHIN_DIR.mkdir(parents=True, exist_ok=True)
        # Persist only jcz-P- / jcz-W- entries
        gen = {k: v for k, v in self._data.items() if k.startswith(("jcz-P-", "jcz-W-"))}
        GENERATED_PATH.write_text(
            json.dumps(gen, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def write_snapshot(self, path: Path) -> Path:
        """Write full merged DB for the Node renderer."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return path

    def missing_letters(self, glyphs: list[str]) -> list[str]:
        return [g for g in glyphs if letter_name(g) not in self._data]
