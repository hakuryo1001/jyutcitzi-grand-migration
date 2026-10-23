"""Variant identity = (atom, box) rounded to one font unit."""

from __future__ import annotations


class BoxRegistry:
    """Map unit-square boxes to stable ids; key is box rounded to 1/1000 em."""

    def __init__(self) -> None:
        self._ids: dict[tuple[float, float, float, float], int] = {}
        self._boxes: list[tuple[float, float, float, float]] = []

    @staticmethod
    def round_box(box: tuple[float, ...] | list[float]) -> tuple[float, float, float, float]:
        # One font unit at UPM 1000 = 0.001 in the unit square.
        return tuple(round(float(x) * 1000) / 1000.0 for x in box)  # type: ignore

    def get_id(self, box: tuple[float, ...] | list[float]) -> int:
        key = self.round_box(box)
        if key not in self._ids:
            self._ids[key] = len(self._boxes)
            self._boxes.append(key)
        return self._ids[key]

    def physical_name(
        self,
        atom: str,
        box: tuple[float, ...] | list[float],
        *,
        tf: bool = False,
        carrier: bool = False,
    ) -> str:
        """Physical glyph name for (atom, box).

        ``carrier=True`` (advance 1000) must not share a glyph with a wrapped
        (advance 0) use of the same box — otherwise ``max(advance)`` steals
        the em and wrapped clusters draw at width 2000.
        """
        from build.gen_variants import atom_tag

        bid = self.get_id(box)
        base = f"jcz.v.{atom_tag(atom)}.b{bid:04d}"
        if tf:
            return f"{base}.tf"
        if carrier:
            return f"{base}.car"
        return base

    def dump(self) -> list[dict]:
        return [{"id": i, "box": list(b)} for i, b in enumerate(self._boxes)]
