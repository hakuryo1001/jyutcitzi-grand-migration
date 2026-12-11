"""Re-export wrap mirrors. The frozen table lives in ``jczspec.wrap_encode``."""

from __future__ import annotations

from jczspec.wrap_encode import MIRROR_BLOCKS, all_semanophore_rows, mirror_cp


def used_mirrors() -> list[tuple[str, int, int]]:
    """(char, radical_cp, mirror_cp) for every wrapslot radical that maps."""
    seen: dict[int, tuple[str, int, int]] = {}
    for row in all_semanophore_rows():
        ch = row["char"]
        if len(ch) != 1:
            continue
        cp = ord(ch)
        m = mirror_cp(cp)
        if m is None:
            from jczspec.wrap_encode import MissingMirror

            raise MissingMirror(f"no display mirror for {ch!r} (U+{cp:04X})")
        seen.setdefault(cp, (ch, cp, m))
    return [seen[k] for k in sorted(seen)]
