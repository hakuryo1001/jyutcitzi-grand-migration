"""Variant identity = (atom, box[, source frame]) rounded to one font unit."""

from __future__ import annotations


class BoxRegistry:
    """Map unit-square boxes to stable ids; key is box rounded to 1/1000 em."""

    def __init__(self) -> None:
        self._ids: dict[tuple[float, float, float, float], int] = {}
        self._boxes: list[tuple[float, float, float, float]] = []
        self._src_ids: dict[tuple[float, float, float, float], int] = {}
        self._src_boxes: list[tuple[float, float, float, float]] = []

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

    def src_suffix(
        self, src_box: tuple[float, ...] | list[float] | None
    ) -> str:
        """Stable suffix when a family source frame differs from face-wide.

        Empty when ``src_box`` is None so no-override names stay identical.
        """
        if src_box is None:
            return ""
        key = tuple(round(float(x) * 10) / 10.0 for x in src_box)  # type: ignore
        if key not in self._src_ids:
            self._src_ids[key] = len(self._src_boxes)
            self._src_boxes.append(key)
        return f".s{self._src_ids[key]:04d}"

    def physical_name(
        self,
        atom: str,
        box: tuple[float, ...] | list[float],
        *,
        tf: bool = False,
        carrier: bool = False,
        src_box: tuple[float, ...] | list[float] | None = None,
    ) -> str:
        """Physical glyph name for (atom, box[, source frame]).

        ``carrier=True`` (advance 1000) must not share a glyph with a wrapped
        (advance 0) use of the same box — otherwise ``max(advance)`` steals
        the em and wrapped clusters draw at width 2000.
        """
        from build.gen_variants import atom_tag

        bid = self.get_id(box)
        base = f"jcz.v.{atom_tag(atom)}.b{bid:04d}{self.src_suffix(src_box)}"
        if tf:
            return f"{base}.tf"
        if carrier:
            return f"{base}.car"
        return base

    def dump(self) -> list[dict]:
        return [{"id": i, "box": list(b)} for i, b in enumerate(self._boxes)]
