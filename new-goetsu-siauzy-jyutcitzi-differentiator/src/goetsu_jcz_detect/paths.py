"""Repo and font locations. Sibling repos are read-only references."""

from __future__ import annotations

from pathlib import Path

REPO_DIR_NAME = "new-goetsu-siauzy-jyutcitzi-differentiator"


def repo_root() -> Path:
    here = Path(__file__).resolve()
    for path in [here.parent, *here.parents]:
        if (path / "pyproject.toml").is_file() and path.name == REPO_DIR_NAME:
            return path
        if (path / "pyproject.toml").is_file() and (path / "fonts").is_dir():
            return path
    raise FileNotFoundError(f"could not locate {REPO_DIR_NAME} root")


def data_dir() -> Path:
    path = repo_root() / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def migration_root() -> Path:
    """Grand-migration repo root (parent of this package)."""
    return repo_root().parent


def maps_dir() -> Path:
    path = migration_root() / "new-jyutcitzi-code" / "maps"
    if not path.is_dir():
        raise FileNotFoundError(f"new-jyutcitzi maps not found: {path}")
    return path


def goetsusioji_font() -> Path:
    root = repo_root()
    candidates = [
        root / "fonts" / "goetsusioji.ttf",
        Path("/Users/bon/Documents/goetsuese/goetsusioji-mapping/goetsusioji.ttf"),
        migration_root() / "old-code" / "goetsu-siauzy-jyutcitzi-differentiator" / "fonts" / "goetsusioji.ttf",
    ]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        "goetsusioji.ttf not found (looked in fonts/ and goetsusioji-mapping)"
    )


def jyutcitzi_font() -> Path:
    """Legacy Jyutcitzi font (BMP PUA + SPUA-A)."""
    path = repo_root() / "fonts" / "JyutcitziWithSourceHanSerifTCRegular.ttf"
    if path.is_file():
        return path
    fallback = (
        migration_root()
        / "old-code"
        / "goetsu-siauzy-jyutcitzi-differentiator"
        / "fonts"
        / "JyutcitziWithSourceHanSerifTCRegular.ttf"
    )
    if fallback.is_file():
        return fallback
    raise FileNotFoundError(f"legacy Jyutcitzi font not found: {path}")


def jyutcitzi_spuab_font() -> Path:
    """New Jyutcitzi font (SPUA-B seats only)."""
    path = repo_root() / "fonts" / "JyutcitziSPUAB-Regular.ttf"
    if path.is_file():
        return path
    fallback = migration_root() / "new-jyutcitzi-code" / "fonts" / "JyutcitziSPUAB-Regular.ttf"
    if fallback.is_file():
        return fallback
    raise FileNotFoundError(f"Jyutcitzi SPUA-B font not found: {path}")


def goetsuese_mapping_json() -> Path:
    path = Path("/Users/bon/Documents/goetsuese/goetsusioji-mapping/mapping/goetsuese-mapping.json")
    if path.is_file():
        return path
    raise FileNotFoundError(f"goetsuese-mapping.json not found: {path}")
