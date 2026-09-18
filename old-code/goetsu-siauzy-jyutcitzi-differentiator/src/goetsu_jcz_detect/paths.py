"""Repo and font locations. Sibling repos are read-only references."""

from __future__ import annotations

from pathlib import Path


def repo_root() -> Path:
    here = Path(__file__).resolve()
    for path in [here.parent, *here.parents]:
        if (path / "pyproject.toml").is_file() and path.name == "goetsu-siauzy-jyutcitzi-differentiator":
            return path
        if (path / "pyproject.toml").is_file() and (path / "fonts").is_dir():
            return path
    raise FileNotFoundError("could not locate goetsu-siauzy-jyutcitzi-differentiator root")


def data_dir() -> Path:
    path = repo_root() / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def goetsusioji_font() -> Path:
    root = repo_root()
    parent = root.parent
    candidates = [
        parent / "goetsusioji-mapping" / "goetsusioji.ttf",
        parent / "goetsusioji-reference" / "goetsusioji.ttf",
        root / "fonts" / "goetsusioji.ttf",
    ]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        "goetsusioji.ttf not found (looked in goetsusioji-mapping and goetsusioji-reference)"
    )


def jyutcitzi_font() -> Path:
    path = repo_root() / "fonts" / "JyutcitziWithSourceHanSerifTCRegular.ttf"
    if not path.is_file():
        raise FileNotFoundError(f"Jyutcitzi font not found: {path}")
    return path


def goetsuese_mapping_json() -> Path:
    path = repo_root().parent / "goetsusioji-mapping" / "mapping" / "goetsuese-mapping.json"
    if not path.is_file():
        raise FileNotFoundError(f"goetsuese-mapping.json not found: {path}")
    return path
