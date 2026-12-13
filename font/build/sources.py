"""Resolve letter-source paths, including fonts that are installed rather than vendored."""

from __future__ import annotations

from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent

BABELSTONE_NAMES = ("BabelStoneHan.ttf", "BabelStone Han.ttf")

_FONT_ROOTS = (
    Path.home() / "Library" / "Fonts",
    Path("/Library/Fonts"),
    Path("/System/Library/Fonts"),
    Path("/System/Library/Fonts/Supplemental"),
)


def _find_installed(names: tuple[str, ...]) -> Path | None:
    for root in _FONT_ROOTS:
        for name in names:
            path = root / name
            if path.is_file():
                return path
    return None


def babelstone_path() -> Path | None:
    """Installed BabelStone Han. Not a repo subset."""
    return _find_installed(BABELSTONE_NAMES)


def resolve_letter_source(spec: str | None) -> Path | None:
    """Map a manifest letter_source to a file.

    Relative paths are repo-rooted. ``$BABELSTONE`` resolves to the installed
    face. Absolute paths and ``~`` are used as given.
    """
    if not spec:
        return None
    token = spec.strip()
    if token == "$BABELSTONE":
        return babelstone_path()
    path = Path(token).expanduser()
    if path.is_absolute():
        return path if path.is_file() else None
    repo_path = REPO / token
    return repo_path if repo_path.is_file() else None
