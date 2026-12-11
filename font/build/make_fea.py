#!/usr/bin/env python3
"""FEA for johab composition — full templates U/D-*/RA/NC/CO/CC + narrow wraps."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from jczspec.inventory import (
    INITIAL_MODE,
    TONE_ATOMS,
    UNARY_MARK,
)

from build.gen_variants import (
    CC_ARITIES,
    CO_HEIGHTS,
    NC_CODA_NS,
    reachable_thickness_map,
    wrap_targets_for,
)


def atom_tag(atom: str) -> str:
    return f"u{ord(atom):04X}"


def atom_glyph(atom: str) -> str:
    return f"jcz.L.{atom_tag(atom)}"


def wrap_key(wrap: str, thickness: str | None = None) -> str:
    wkey = wrap.replace("-", "_")
    if thickness:
        return f"{wkey}_{thickness}"
    return wkey


def var_name(
    atom: str,
    template: str,
    slot: str,
    wrap: str,
    *,
    tf: bool = False,
    thickness: str | None = None,
) -> str:
    logical = (
        f"jcz.v.{atom_tag(atom)}.{template}.{slot}.{wrap_key(wrap, thickness)}"
    )
    if tf:
        logical += ".tf"
    try:
        from build.gen_variants import NAME_MAP

        return NAME_MAP.get(logical, logical)
    except Exception:
        return logical


def sem_var(cp: int, wrap: str, inset: str = "k0", *, tf: bool = False) -> str:
    name = f"jcz.s.{cp:04X}.{wrap}.{inset}"
    return f"{name}.tf" if tf else name


def wrap_thicknesses(
    wrap: str, present: dict[tuple[str, str], list[str]] | None = None
) -> list[str | None]:
    return [th for _wkey, th in wrap_targets_for(wrap, present)]


def _continuation_lookups(atoms: list[str]) -> list[str]:
    """A letter selector becomes the joiner plus that letter.

    Runs after the radical pair is consumed, so a selector inside a radical
    pair is not also read as a letter. The heads U+E0100 and U+E0101 are
    never letter selectors.
    """
    from jczspec.continuations import mark_for
    from jczspec.selectors import glyph_name

    rows: list[tuple[str, str]] = []
    seen: set[str] = set()
    for atom in atoms:
        if atom in seen:
            continue
        seen.add(atom)
        mark = mark_for(atom)
        if mark is None:
            continue
        rows.append((glyph_name(mark), atom_glyph(atom)))
    if not rows:
        return []
    lines = ["lookup VS_CONT useExtension {"]
    for glyph, letter in rows:
        lines.append(f"  sub {glyph} by jcz.J {letter};")
    lines.append("} VS_CONT;")
    return lines


def _selector_lookups(semanophores: list[dict], atoms: list[str] | None = None) -> list[str]:
    """Rewrite a variation-selector pair into the joiner plus the radical glyph.

    Both replacements are one glyph to one glyph. Replacing the first selector
    with two glyphs shifts the second selector out of the rule, and a letter
    continuation then draws that leftover as an extra em. The head becomes
    ``jcz.J``. The low selector becomes the radical. Neither lookup is listed
    in the feature, so one selector on its own does not become a radical.
    ``VS_LONE`` deletes a selector the pair rule did not consume.
    """
    from jczspec.selectors import iter_pairs, selector_codepoints

    rows = list(iter_pairs(semanophores))
    if not rows:
        return []
    lines: list[str] = []
    heads = sorted({row["g1"] for row in rows})
    lines.append("lookup VS_HEAD useExtension {")
    for name in heads:
        lines.append(f"  sub {name} by jcz.J;")
    lines.append("} VS_HEAD;")
    for n, row in enumerate(rows):
        lines.append(f"lookup VS_LOW_{n} useExtension {{")
        lines.append(f"  sub {row['g2']} by {row['sem']};")
        lines.append(f"}} VS_LOW_{n};")
    lines.append("lookup VS_PAIR useExtension {")
    for n, row in enumerate(rows):
        lines.append(
            f"  sub {row['g1']}' lookup VS_HEAD {row['g2']}' lookup VS_LOW_{n};"
        )
    lines.append("} VS_PAIR;")
    lines.extend(_continuation_lookups(atoms or []))
    names = [name for _cp, name in selector_codepoints(semanophores)]
    lines.append("lookup VS_LONE useExtension {")
    for name in names:
        lines.append(f"  sub {name} by NULL;")
    lines.append("} VS_LONE;")
    lines.append("")
    return lines


def generate_fea(
    consonants: list[str],
    finals: list[str],
    semanophores: list[dict],
    templates: list[str] | None = None,
    wrap_classes: list[str] | None = None,
    unary_mark: str | None = None,
    tones: list[str] | None = None,
    *,
    skip_seats: bool = False,
    atom_ok: Callable[[str], bool] | None = None,
    seat_available: set[str] | None = None,
) -> str:
    templates = templates or ["U", "D-LR", "D-TB", "RA", "NC", "CO", "CC"]
    wrap_classes = wrap_classes or ["full", "s-left", "s-top"]
    unary = unary_mark or UNARY_MARK
    tone_atoms = list(tones or TONE_ATOMS)
    # Legacy SPUA tone seats share the Mn glyph via cmap; @T is Mn only.
    tmpl_set = set(templates)
    c_tb = [c for c in consonants if INITIAL_MODE.get(c, "lr") == "tb"]
    c_lr = [c for c in consonants if INITIAL_MODE.get(c, "lr") == "lr"]
    letters = list(dict.fromkeys(consonants + finals))  # phonetics for unary letter

    t_all = [atom_glyph(a) for a in tone_atoms]
    present_th, _dropped = reachable_thickness_map(
        {"semanophores": semanophores}, atom_ok=atom_ok
    )
    lines = [
        "languagesystem DFLT dflt;",
        "languagesystem hani dflt;",
        "",
        f"@C = [{' '.join(atom_glyph(a) for a in consonants)}];",
        f"@F = [{' '.join(atom_glyph(a) for a in finals)}];",
        f"@L = [{' '.join(atom_glyph(a) for a in letters)}];",
        f"@U = [{atom_glyph(unary)}];",
        f"@T = [{' '.join(t_all)}];",
    ]
    if c_tb:
        lines.append(f"@C_TB = [{' '.join(atom_glyph(a) for a in c_tb)}];")
    if c_lr:
        lines.append(f"@C_LR = [{' '.join(atom_glyph(a) for a in c_lr)}];")

    try:
        from build.inventory_path import inventory_path
        from jczspec.semanophores import thickness_for as _thickness_for
    except Exception:  # pragma: no cover
        def _thickness_for(char: str, wrap: str, path=None) -> str | None:  # type: ignore
            return None

        def inventory_path():  # type: ignore
            return None

    # @SEM_<wrap> for non-split wraps; @SEM_<wrap>_<thickness> for split wraps.
    by_wrap: dict[str, list[tuple[str, int]]] = {}
    by_wrap_th: dict[tuple[str, str], list[tuple[str, int]]] = {}
    for s in semanophores:
        w = s["wrap"]
        gname = f"jcz.sem.{s['cp']:04X}.{w}"
        by_wrap.setdefault(w, []).append((gname, s["cp"]))
        th = _thickness_for(s["char"], w, inventory_path())
        if th:
            by_wrap_th.setdefault((w, th), []).append((gname, s["cp"]))
    for w, ns in by_wrap.items():
        seen_n: list[str] = []
        for n, _cp in ns:
            if n not in seen_n:
                seen_n.append(n)
        lines.append(f"@SEM_{w.replace('-', '_')} = [{' '.join(seen_n)}];")
    for (w, th), ns in sorted(by_wrap_th.items()):
        seen_n = []
        for n, _cp in ns:
            if n not in seen_n:
                seen_n.append(n)
        if seen_n:
            lines.append(
                f"@SEM_{wrap_key(w, th)} = [{' '.join(seen_n)}];"
            )
    # Union of every SEM class — classical dual liga ignore guard.
    sem_any: list[str] = []
    for w, ns in by_wrap.items():
        for n, _cp in ns:
            if n not in sem_any:
                sem_any.append(n)
    if sem_any:
        lines.append(f"@SEM_ANY = [{' '.join(sem_any)}];")
    lines.append("")
    # Defined first so these lookups sort ahead of seat expansion and wrap.
    # HarfBuzz runs a feature's lookups by index, not by the order listed below.
    selector_lines = _selector_lookups(
        semanophores, list(dict.fromkeys([*consonants, *finals, unary]))
    )
    lines.extend(selector_lines)

    def sub_class(
        lookup: str,
        src_cls: str,
        atoms: list[str],
        template: str,
        slot: str,
        wrap: str = "full",
        *,
        with_tf: bool = True,
        thickness: str | None = None,
    ) -> None:
        vnames = [
            var_name(a, template, slot, wrap, thickness=thickness) for a in atoms
        ]
        lines.append(f"@{lookup} = [{' '.join(vnames)}];")
        lines.append(
            f"lookup {lookup} useExtension {{ sub {src_cls} by @{lookup}; }} {lookup};"
        )
        # Toneful lookups alias the same glyphs as toneless (NAME_MAP *.tf).
        # The letter keeps its advance; T.mk.full follows at advance 0.
        if with_tf:
            tf_names = [
                var_name(a, template, slot, wrap, tf=True, thickness=thickness)
                for a in atoms
            ]
            tfl = f"{lookup}_tf"
            lines.append(f"@{tfl} = [{' '.join(tf_names)}];")
            lines.append(
                f"lookup {tfl} useExtension {{ sub {src_cls} by @{tfl}; }} {tfl};"
            )

    def sub_cell(
        lookup: str,
        atoms: list[str],
        template: str,
        slot: str,
        w: str = "full",
        *,
        tf: bool = False,
    ) -> None:
        # Last-slot one-to-one. `.tf` names alias the same glyph.
        body = " ".join(
            f"sub {atom_glyph(a)} by {var_name(a, template, slot, w, tf=tf)};"
            for a in atoms
        )
        lines.append(f"lookup {lookup} useExtension {{ {body} }} {lookup};")

    # --- Duals ---
    def emit_dual(tmpl: str, c_class: str, c_atoms: list[str]) -> None:
        if not c_atoms or tmpl not in tmpl_set:
            return
        for w in wrap_classes:
            for th in wrap_thicknesses(w, present_th):
                wkey = wrap_key(w, th)
                sub_class(
                    f"SUB_{tmpl}_on_{wkey}",
                    c_class,
                    c_atoms,
                    tmpl,
                    "on",
                    w,
                    thickness=th,
                )
                sub_class(
                    f"SUB_{tmpl}_nu_{wkey}",
                    "@F",
                    finals,
                    tmpl,
                    "nu",
                    w,
                    thickness=th,
                )
            if w == "full":
                sub_cell(f"SUBC_{tmpl}_nu", finals, tmpl, "nu")
                sub_cell(f"SUBC_{tmpl}_nu_tf", finals, tmpl, "nu", tf=True)

    if "D-TB" in tmpl_set:
        emit_dual("D-TB", "@C_TB", c_tb)
    if "D-LR" in tmpl_set:
        emit_dual("D-LR", "@C_LR", c_lr)

    # --- RA (onset/nucleus slots are mode-specific: on_tb/nu_tb vs on/nu_lr) ---
    def emit_ra(c_class: str, c_atoms: list[str], mode: str) -> None:
        if not c_atoms or "RA" not in tmpl_set:
            return
        tag = c_class[1:]
        on_slot = "on_tb" if mode == "tb" else "on"
        nu_slot = f"nu_{mode}"
        for w in wrap_classes:
            for th in wrap_thicknesses(w, present_th):
                wkey = wrap_key(w, th)
                for slot, atoms, cls in (
                    (on_slot, c_atoms, c_class),
                    (nu_slot, finals, "@F"),
                    ("co", consonants, "@C"),
                ):
                    sub_class(
                        f"SUB_RA_{slot}_{wkey}_{tag}",
                        cls,
                        atoms,
                        "RA",
                        slot,
                        w,
                        thickness=th,
                    )
            if w == "full":
                sub_cell(f"SUBC_RA_co_{tag}", consonants, "RA", "co")
                sub_cell(f"SUBC_RA_co_{tag}_tf", consonants, "RA", "co", tf=True)

    emit_ra("@C_TB", c_tb, "tb")
    emit_ra("@C_LR", c_lr, "lr")

    # --- Unary ---
    if "U" in tmpl_set:
        for w in wrap_classes:
            for th in wrap_thicknesses(w, present_th):
                wkey = wrap_key(w, th)
                sub_class(
                    f"SUB_U_mk_{wkey}", "@U", [unary], "U", "mk", w, thickness=th
                )
                sub_class(
                    f"SUB_U_lt_{wkey}", "@L", letters, "U", "lt", w, thickness=th
                )
            if w == "full":
                sub_cell("SUBC_U_lt", letters, "U", "lt")
                sub_cell("SUBC_U_lt_tf", letters, "U", "lt", tf=True)

    # --- CO ---
    if "CO" in tmpl_set:
        for h in CO_HEIGHTS:
            for w in wrap_classes:
                for th in wrap_thicknesses(w, present_th):
                    wkey = wrap_key(w, th)
                    for i in range(h):
                        slot = f"h{h}on{i}"
                        is_last = i == h - 1 and w == "full"
                        if is_last:
                            sub_cell(f"SUBC_CO_{slot}", consonants, "CO", slot)
                            sub_cell(
                                f"SUBC_CO_{slot}_tf", consonants, "CO", slot, tf=True
                            )
                        else:
                            sub_class(
                                f"SUB_CO_{slot}_{wkey}",
                                "@C",
                                consonants,
                                "CO",
                                slot,
                                w,
                                thickness=th,
                            )

    # --- NC ---
    if "NC" in tmpl_set:
        for cn in NC_CODA_NS:
            for w in wrap_classes:
                for th in wrap_thicknesses(w, present_th):
                    wkey = wrap_key(w, th)
                    sub_class(
                        f"SUB_NC_c{cn}nu_{wkey}",
                        "@F",
                        finals,
                        "NC",
                        f"c{cn}nu",
                        w,
                        thickness=th,
                    )
                    for i in range(cn):
                        slot = f"c{cn}co{i}"
                        is_last = i == cn - 1 and w == "full"
                        if is_last:
                            sub_cell(f"SUBC_NC_{slot}", consonants, "NC", slot)
                            sub_cell(
                                f"SUBC_NC_{slot}_tf", consonants, "NC", slot, tf=True
                            )
                        else:
                            sub_class(
                                f"SUB_NC_{slot}_{wkey}",
                                "@C",
                                consonants,
                                "NC",
                                slot,
                                w,
                                thickness=th,
                            )

    # --- CC ---
    if "CC" in tmpl_set:
        for on_n, co_n in CC_ARITIES:
            if on_n == 1 and co_n >= 2:
                lone_modes: list[tuple[str | None, list[str], str]] = [
                    ("tb", c_tb, "@C_TB"),
                    ("lr", c_lr, "@C_LR"),
                ]
            else:
                lone_modes = [(None, consonants, "@C")]
            for mode, onset_atoms, onset_cls in lone_modes:
                if not onset_atoms and mode is not None:
                    continue
                suffix = f"_{mode}" if mode else ""
                for w in wrap_classes:
                    for th in wrap_thicknesses(w, present_th):
                        wkey = wrap_key(w, th)
                        for i in range(on_n):
                            slot = f"o{on_n}c{co_n}on{i}{suffix}"
                            sub_class(
                                f"SUB_CC_{slot}_{wkey}",
                                onset_cls,
                                onset_atoms,
                                "CC",
                                slot,
                                w,
                                thickness=th,
                            )
                        slot_nu = f"o{on_n}c{co_n}nu{suffix}"
                        if co_n == 0 and w == "full":
                            sub_cell(f"SUBC_CC_{slot_nu}", finals, "CC", slot_nu)
                            sub_cell(
                                f"SUBC_CC_{slot_nu}_tf",
                                finals,
                                "CC",
                                slot_nu,
                                tf=True,
                            )
                        else:
                            sub_class(
                                f"SUB_CC_{slot_nu}_{wkey}",
                                "@F",
                                finals,
                                "CC",
                                slot_nu,
                                w,
                                thickness=th,
                            )
                        for i in range(co_n):
                            slot = f"o{on_n}c{co_n}co{i}{suffix}"
                            is_last = i == co_n - 1 and w == "full"
                            if is_last:
                                sub_cell(f"SUBC_CC_{slot}", consonants, "CC", slot)
                                sub_cell(
                                    f"SUBC_CC_{slot}_tf",
                                    consonants,
                                    "CC",
                                    slot,
                                    tf=True,
                                )
                            else:
                                sub_class(
                                    f"SUB_CC_{slot}_{wkey}",
                                    "@C",
                                    consonants,
                                    "CC",
                                    slot,
                                    w,
                                    thickness=th,
                                )
        # o2c1 short FEA names (mapped onto long slots via NAME_MAP)
        for w in wrap_classes:
            for th in wrap_thicknesses(w, present_th):
                wkey = wrap_key(w, th)
                for slot, atoms, cls in (
                    ("on0", consonants, "@C"),
                    ("on1", consonants, "@C"),
                    ("nu", finals, "@F"),
                    ("co", consonants, "@C"),
                ):
                    if slot == "co" and w == "full":
                        sub_cell("SUBC_CC_co", consonants, "CC", "co")
                        sub_cell("SUBC_CC_co_tf", consonants, "CC", "co", tf=True)
                    else:
                        sub_class(
                            f"SUB_CC_{slot}_{wkey}",
                            cls,
                            atoms,
                            "CC",
                            slot,
                            w,
                            thickness=th,
                        )

    for w, ns in by_wrap.items():
        wkey = w.replace("-", "_")
        # One sub per unique (name → variant); names already include wrap.
        # Toneful radical lookup uses the same unscaled sem glyph.
        seen_n: set[str] = set()
        parts: list[str] = []
        parts_tf: list[str] = []
        for n, cp in ns:
            if n in seen_n:
                continue
            seen_n.add(n)
            parts.append(f"sub {n} by {sem_var(cp, w)};")
            parts_tf.append(f"sub {n} by {sem_var(cp, w)};")
        body = " ".join(parts)
        body_tf = " ".join(parts_tf)
        lines.append(f"lookup SEMV_{wkey} useExtension {{ {body} }} SEMV_{wkey};")
        lines.append(
            f"lookup SEMV_{wkey}_tf useExtension {{ {body_tf} }} SEMV_{wkey}_tf;"
        )

    # Tone mark overlays: T.mk.full is advance 0 with ink shifted one em left
    # (it follows the letter carrier). Wrapped tones stay advance 0, unshifted.
    # Map both Mn and legacy SPUA seats → T.mk variants (by draw identity).
    for w in wrap_classes:
        wkey = w.replace("-", "_")
        body_parts = [
            f"sub {atom_glyph(a)} by {var_name(a, 'T', 'mk', w)};"
            for a in tone_atoms
        ]
        lines.append(
            f"lookup SUB_T_mk_{wkey} useExtension {{ {' '.join(body_parts)} }} SUB_T_mk_{wkey};"
        )
    # Linear letter + Mn (no ZWJ): the letter keeps advance 1000.
    # The unary mark still goes to its zero-advance mark-slot glyph.
    lines.append(
        f"lookup SUB_U_lin_fit useExtension {{ sub {atom_glyph(unary)} by jcz.L.{atom_tag(unary)}.tf; }} SUB_U_lin_fit;"
    )
    lines.append("")

    def tf_lookup(name: str, wrap: str = "full", *, toneful: bool) -> str:
        """Toneful chains use *.tf names, which alias the unscaled glyph."""
        del wrap  # wrap no longer gates .tf (kept for call-site clarity)
        if not toneful:
            return name
        return f"{name}_tf"

    def sem_lookup(w: str, *, toneful: bool) -> str:
        wkey = w.replace("-", "_")
        return f"SEMV_{wkey}_tf" if toneful else f"SEMV_{wkey}"

    def tone_tail(w: str, *, toneful: bool) -> str:
        # Mn tone follows the last letter with no joiner.
        if not toneful:
            return ""
        wkey = w.replace("-", "_")
        return f"@T' lookup SUB_T_mk_{wkey} "

    # Classical dual single-glyph caches (Hangul-syllable analogue).
    def pre_name(tmpl: str, onset: str, final: str, wrap: str = "full") -> str:
        wkey = wrap.replace("-", "_")
        if wrap == "full":
            return f"jcz.pre.{tmpl}.{atom_tag(onset)}.{atom_tag(final)}"
        return f"jcz.pre.{tmpl}.{atom_tag(onset)}.{atom_tag(final)}.{wkey}"

    # Classical dual caches: bare duals only (wrapped caches dropped — BoxRegistry).
    classical_wrap_liga: list[str] = []
    classical_dual_liga: list[str] = []
    if "D-TB" in tmpl_set or "D-LR" in tmpl_set:
        for c in consonants:
            mode = INITIAL_MODE.get(c, "lr")
            tmpl = "D-TB" if mode == "tb" else "D-LR"
            if tmpl not in tmpl_set:
                continue
            for f in finals:
                classical_dual_liga.append(
                    f"  sub {atom_glyph(c)} jcz.J {atom_glyph(f)} by {pre_name(tmpl, c, f)};"
                )
    # ----- ccmp rules (longest / toneful first) -----
    def sem_class(w: str, thickness: str | None) -> str:
        """Glyph class for the trailing radical in a wrap chain."""
        if thickness and (w, thickness) in present_th:
            return f"@SEM_{wrap_key(w, thickness)}"
        return f"@SEM_{w.replace('-', '_')}"

    def dual_rule(
        tmpl: str,
        c_class: str,
        w: str,
        *,
        toneful: bool = False,
        thickness: str | None = None,
    ) -> str:
        wkey = wrap_key(w, thickness)
        tbit = tone_tail(w, toneful=toneful).strip()
        on = tf_lookup(f"SUB_{tmpl}_on_{wkey}", w, toneful=toneful)
        if w == "full":
            nu = tf_lookup(f"SUBC_{tmpl}_nu", w, toneful=toneful)
            core = f"sub {c_class}' lookup {on} jcz.J' @F' lookup {nu}"
            return f"{core} {tbit};" if tbit else f"{core};"
        nu = tf_lookup(f"SUB_{tmpl}_nu_{wkey}", w, toneful=toneful)
        return (
            f"sub {c_class}' lookup {on} "
            f"jcz.J' @F' lookup {nu} "
            f"{(tbit + ' ') if tbit else ''}"
            f"jcz.J' {sem_class(w, thickness)}' lookup {sem_lookup(w, toneful=toneful)};"
        )

    def ra_rule(
        c_class: str,
        w: str,
        mode: str,
        *,
        toneful: bool = False,
        thickness: str | None = None,
    ) -> str:
        tag = c_class[1:]
        wkey = wrap_key(w, thickness)
        on_slot = "on_tb" if mode == "tb" else "on"
        nu = f"nu_{mode}"
        tbit = tone_tail(w, toneful=toneful).strip()
        on = tf_lookup(f"SUB_RA_{on_slot}_{wkey}_{tag}", w, toneful=toneful)
        nu_lk = tf_lookup(f"SUB_RA_{nu}_{wkey}_{tag}", w, toneful=toneful)
        if w == "full":
            co = tf_lookup(f"SUBC_RA_co_{tag}", w, toneful=toneful)
            core = (
                f"sub {c_class}' lookup {on} "
                f"jcz.J' @F' lookup {nu_lk} "
                f"jcz.J' @C' lookup {co}"
            )
            return f"{core} {tbit};" if tbit else f"{core};"
        co = tf_lookup(f"SUB_RA_co_{wkey}_{tag}", w, toneful=toneful)
        return (
            f"sub {c_class}' lookup {on} "
            f"jcz.J' @F' lookup {nu_lk} "
            f"jcz.J' @C' lookup {co} "
            f"{(tbit + ' ') if tbit else ''}"
            f"jcz.J' {sem_class(w, thickness)}' lookup {sem_lookup(w, toneful=toneful)};"
        )

    def cc_rule(
        on_n: int,
        co_n: int,
        w: str,
        *,
        mode: str | None = None,
        toneful: bool = False,
        thickness: str | None = None,
    ) -> str:
        wkey = wrap_key(w, thickness)
        suffix = f"_{mode}" if mode else ""
        onset_cls = {"tb": "@C_TB", "lr": "@C_LR"}.get(mode or "", "@C")
        tbit = tone_tail(w, toneful=toneful)
        parts = []
        for i in range(on_n):
            slot = f"o{on_n}c{co_n}on{i}{suffix}"
            lk = tf_lookup(f"SUB_CC_{slot}_{wkey}", w, toneful=toneful)
            parts.append(f"{onset_cls}' lookup {lk}")
            parts.append("jcz.J'")
        slot_nu = f"o{on_n}c{co_n}nu{suffix}"
        if co_n == 0 and w == "full":
            nu_lk = tf_lookup(f"SUBC_CC_{slot_nu}", w, toneful=toneful)
            parts.append(f"@F' lookup {nu_lk}")
            if tbit:
                parts.append(tbit.strip())
        else:
            nu_lk = tf_lookup(f"SUB_CC_{slot_nu}_{wkey}", w, toneful=toneful)
            parts.append(f"@F' lookup {nu_lk}")
            if co_n == 0:
                if tbit:
                    parts.append(tbit.strip())
                parts.append(
                    f"jcz.J' {sem_class(w, thickness)}' lookup {sem_lookup(w, toneful=toneful)}"
                )
        for i in range(co_n):
            parts.append("jcz.J'")
            slot = f"o{on_n}c{co_n}co{i}{suffix}"
            if i == co_n - 1 and w == "full":
                co_lk = tf_lookup(f"SUBC_CC_{slot}", w, toneful=toneful)
                parts.append(f"@C' lookup {co_lk}")
                if tbit:
                    parts.append(tbit.strip())
            elif i == co_n - 1 and w != "full":
                co_lk = tf_lookup(f"SUB_CC_{slot}_{wkey}", w, toneful=toneful)
                parts.append(f"@C' lookup {co_lk}")
                if tbit:
                    parts.append(tbit.strip())
                parts.append(
                    f"jcz.J' {sem_class(w, thickness)}' lookup {sem_lookup(w, toneful=toneful)}"
                )
            else:
                co_lk = tf_lookup(f"SUB_CC_{slot}_{wkey}", w, toneful=toneful)
                parts.append(f"@C' lookup {co_lk}")
        return "sub " + " ".join(parts) + ";"

    def emit_cc_rules(
        w: str, *, toneful: bool, thickness: str | None = None
    ) -> None:
        for on_n, co_n in sorted(CC_ARITIES, key=lambda t: -(t[0] + t[1])):
            if on_n == 1 and co_n >= 2:
                if c_tb:
                    body_ext.append(
                        "  "
                        + cc_rule(
                            on_n,
                            co_n,
                            w,
                            mode="tb",
                            toneful=toneful,
                            thickness=thickness,
                        )
                    )
                if c_lr:
                    body_ext.append(
                        "  "
                        + cc_rule(
                            on_n,
                            co_n,
                            w,
                            mode="lr",
                            toneful=toneful,
                            thickness=thickness,
                        )
                    )
            else:
                body_ext.append(
                    "  "
                    + cc_rule(on_n, co_n, w, toneful=toneful, thickness=thickness)
                )

    def co_rule(
        h: int, w: str, *, toneful: bool = False, thickness: str | None = None
    ) -> str:
        wkey = wrap_key(w, thickness)
        tbit = tone_tail(w, toneful=toneful)
        parts = []
        for i in range(h):
            slot = f"h{h}on{i}"
            if i:
                parts.append("jcz.J'")
            if i == h - 1 and w == "full":
                lk = tf_lookup(f"SUBC_CO_{slot}", w, toneful=toneful)
                parts.append(f"@C' lookup {lk}")
                if tbit:
                    parts.append(tbit.strip())
            elif i == h - 1:
                lk = tf_lookup(f"SUB_CO_{slot}_{wkey}", w, toneful=toneful)
                parts.append(f"@C' lookup {lk}")
                if tbit:
                    parts.append(tbit.strip())
                parts.append(
                    f"jcz.J' {sem_class(w, thickness)}' lookup {sem_lookup(w, toneful=toneful)}"
                )
            else:
                lk = tf_lookup(f"SUB_CO_{slot}_{wkey}", w, toneful=toneful)
                parts.append(f"@C' lookup {lk}")
        return "sub " + " ".join(parts) + ";"

    def nc_rule(
        cn: int, w: str, *, toneful: bool = False, thickness: str | None = None
    ) -> str:
        wkey = wrap_key(w, thickness)
        tbit = tone_tail(w, toneful=toneful)
        nu_lk = tf_lookup(f"SUB_NC_c{cn}nu_{wkey}", w, toneful=toneful)
        parts = [f"@F' lookup {nu_lk}"]
        for i in range(cn):
            parts.append("jcz.J'")
            slot = f"c{cn}co{i}"
            if i == cn - 1 and w == "full":
                lk = tf_lookup(f"SUBC_NC_{slot}", w, toneful=toneful)
                parts.append(f"@C' lookup {lk}")
                if tbit:
                    parts.append(tbit.strip())
            elif i == cn - 1:
                lk = tf_lookup(f"SUB_NC_{slot}_{wkey}", w, toneful=toneful)
                parts.append(f"@C' lookup {lk}")
                if tbit:
                    parts.append(tbit.strip())
                parts.append(
                    f"jcz.J' {sem_class(w, thickness)}' lookup {sem_lookup(w, toneful=toneful)}"
                )
            else:
                lk = tf_lookup(f"SUB_NC_{slot}_{wkey}", w, toneful=toneful)
                parts.append(f"@C' lookup {lk}")
        return "sub " + " ".join(parts) + ";"

    def u_rule(
        w: str, *, toneful: bool = False, thickness: str | None = None
    ) -> str:
        wkey = wrap_key(w, thickness)
        tbit = tone_tail(w, toneful=toneful).strip()
        mk = tf_lookup(f"SUB_U_mk_{wkey}", w, toneful=toneful)
        if w == "full":
            lt = tf_lookup("SUBC_U_lt", w, toneful=toneful)
            core = f"sub @U' lookup {mk} jcz.J' @L' lookup {lt}"
            return f"{core} {tbit};" if tbit else f"{core};"
        lt = tf_lookup(f"SUB_U_lt_{wkey}", w, toneful=toneful)
        return (
            f"sub @U' lookup {mk} jcz.J' @L' lookup {lt} "
            f"{(tbit + ' ') if tbit else ''}"
            f"jcz.J' {sem_class(w, thickness)}' lookup {sem_lookup(w, toneful=toneful)};"
        )

    def o2c1_wrap_rule(
        w: str, *, toneful: bool, thickness: str | None = None
    ) -> str:
        wkey = wrap_key(w, thickness)
        tbit = tone_tail(w, toneful=toneful).strip()
        a = tf_lookup(f"SUB_CC_on0_{wkey}", w, toneful=toneful)
        b = tf_lookup(f"SUB_CC_on1_{wkey}", w, toneful=toneful)
        c = tf_lookup(f"SUB_CC_nu_{wkey}", w, toneful=toneful)
        d = tf_lookup(f"SUB_CC_co_{wkey}", w, toneful=toneful)
        return (
            f"sub @C' lookup {a} jcz.J' @C' lookup {b} "
            f"jcz.J' @F' lookup {c} jcz.J' @C' lookup {d} "
            f"{(tbit + ' ') if tbit else ''}"
            f"jcz.J' {sem_class(w, thickness)}' lookup {sem_lookup(w, toneful=toneful)};"
        )

    def o2c1_full_rule(*, toneful: bool) -> str:
        tbit = tone_tail("full", toneful=toneful).strip()
        a = tf_lookup("SUB_CC_on0_full", "full", toneful=toneful)
        b = tf_lookup("SUB_CC_on1_full", "full", toneful=toneful)
        c = tf_lookup("SUB_CC_nu_full", "full", toneful=toneful)
        co = tf_lookup("SUBC_CC_co", "full", toneful=toneful)
        core = (
            f"sub @C' lookup {a} jcz.J' @C' lookup {b} "
            f"jcz.J' @F' lookup {c} jcz.J' @C' lookup {co}"
        )
        return f"{core} {tbit};" if tbit else f"{core};"

    # Extended overlays first (toneful then toneless), then classical dual caches.
    body_ext: list[str] = []
    body_dual: list[str] = []
    # Linear letter+tone (no joiner) must run AFTER joined wrap/full chains.
    # HarfBuzz skips Default_Ignorable ZWJ during matching, so a leading linear
    # rule would steal U J L T J SEM (and U J L T) as if they were U L T.
    linear_tone_rules = [
        "  ignore sub @U @L' @T' jcz.J @SEM_ANY;"
        if sem_any
        else None,
        "  ignore sub @L' @T' jcz.J @SEM_ANY;" if sem_any else None,
        "  sub @U' lookup SUB_U_lin_fit @L' @T' lookup SUB_T_mk_full;",
        "  sub @L' @T' lookup SUB_T_mk_full;",
    ]
    def thickness_ok(w: str, th: str | None) -> bool:
        if th is None:
            return True
        return bool(by_wrap_th.get((w, th)))

    for toneful in (True, False):
        for w in wrap_classes:
            if w == "full":
                continue
            for th in wrap_thicknesses(w, present_th):
                if not thickness_ok(w, th):
                    continue
                if "CC" in tmpl_set:
                    emit_cc_rules(w, toneful=toneful, thickness=th)
                    body_ext.append(
                        "  " + o2c1_wrap_rule(w, toneful=toneful, thickness=th)
                    )
                if "CO" in tmpl_set:
                    for h in sorted(CO_HEIGHTS, reverse=True):
                        body_ext.append(
                            "  " + co_rule(h, w, toneful=toneful, thickness=th)
                        )
                if "NC" in tmpl_set:
                    for cn in sorted(NC_CODA_NS, reverse=True):
                        body_ext.append(
                            "  " + nc_rule(cn, w, toneful=toneful, thickness=th)
                        )
                if "RA" in tmpl_set:
                    if c_tb:
                        body_ext.append(
                            "  "
                            + ra_rule(
                                "@C_TB", w, "tb", toneful=toneful, thickness=th
                            )
                        )
                    if c_lr:
                        body_ext.append(
                            "  "
                            + ra_rule(
                                "@C_LR", w, "lr", toneful=toneful, thickness=th
                            )
                        )
                if "U" in tmpl_set:
                    body_ext.append(
                        "  " + u_rule(w, toneful=toneful, thickness=th)
                    )
                # Wrapped duals (toneful and toneless) must run before CLASSICAL_DUAL
                # liga. The liga consumes C J F before the trailing J + radical is
                # seen, so toneless wraps used to land as jcz.pre.* + bare radical.
                if c_tb and "D-TB" in tmpl_set:
                    body_ext.append(
                        "  "
                        + dual_rule(
                            "D-TB",
                            "@C_TB",
                            w,
                            toneful=toneful,
                            thickness=th,
                        )
                    )
                if c_lr and "D-LR" in tmpl_set:
                    body_ext.append(
                        "  "
                        + dual_rule(
                            "D-LR",
                            "@C_LR",
                            w,
                            toneful=toneful,
                            thickness=th,
                        )
                    )

        if "CC" in tmpl_set:
            emit_cc_rules("full", toneful=toneful)
            body_ext.append("  " + o2c1_full_rule(toneful=toneful))
        if "CO" in tmpl_set:
            for h in sorted(CO_HEIGHTS, reverse=True):
                body_ext.append("  " + co_rule(h, "full", toneful=toneful))
        if "NC" in tmpl_set:
            for cn in sorted(NC_CODA_NS, reverse=True):
                body_ext.append("  " + nc_rule(cn, "full", toneful=toneful))
        if "RA" in tmpl_set:
            if c_tb:
                body_ext.append("  " + ra_rule("@C_TB", "full", "tb", toneful=toneful))
            if c_lr:
                body_ext.append("  " + ra_rule("@C_LR", "full", "lr", toneful=toneful))
        if "U" in tmpl_set:
            body_ext.append("  " + u_rule("full", toneful=toneful))
        if toneful:
            if c_tb and "D-TB" in tmpl_set:
                body_ext.append(
                    "  " + dual_rule("D-TB", "@C_TB", "full", toneful=True)
                )
            if c_lr and "D-LR" in tmpl_set:
                body_ext.append(
                    "  " + dual_rule("D-LR", "@C_LR", "full", toneful=True)
                )
        else:
            if c_tb and "D-TB" in tmpl_set:
                body_dual.append(
                    "  " + dual_rule("D-TB", "@C_TB", "full", toneful=False)
                )
            if c_lr and "D-LR" in tmpl_set:
                body_dual.append(
                    "  " + dual_rule("D-LR", "@C_LR", "full", toneful=False)
                )

    for rule in linear_tone_rules:
        if rule:
            body_ext.append(rule)

    # Wrap caches: named liga lookup (all same type).
    if classical_wrap_liga:
        lines.append("lookup CLASSICAL_WRAP {")
        lines.extend(classical_wrap_liga)
        lines.append("} CLASSICAL_WRAP;")
        lines.append("")

    # Classical dual liga is inlined in the feature (not a named lookup) so we can
    # pair it with an ignore that blocks C J F when @T, J @C, or J @SEM_ANY follows —
    # otherwise the liga steals prefixes from toneful duals, RA/CC, and wraps.
    classical_dual_block: list[str] = []
    if classical_dual_liga:
        classical_dual_block.append("  ignore sub @C jcz.J @F' @T;")
        classical_dual_block.append("  ignore sub @C jcz.J @F' jcz.J @C;")
        if sem_any:
            classical_dual_block.append(
                "  ignore sub @C jcz.J @F' jcz.J @SEM_ANY;"
            )
        classical_dual_block.extend(classical_dual_liga)

    if not skip_seats:
        from build.seat_fea import generate_seat_fea, seat_fea_feature_prefix

        seat_block = generate_seat_fea(
            available=seat_available, sem_any=bool(sem_any)
        )
        lines.append(seat_block)

    for feat in ("ccmp", "liga", "rlig"):
        lines.append(f"feature {feat} {{")
        if selector_lines:
            lines.append("  lookup VS_PAIR;")
            if any(ln.startswith("lookup VS_CONT") for ln in selector_lines):
                lines.append("  lookup VS_CONT;")
            lines.append("  lookup VS_LONE;")
        if not skip_seats:
            from build.seat_fea import seat_fea_feature_prefix

            lines.append("  lookup DROP_DANGLING_JOINER;")
            lines.append(seat_fea_feature_prefix().rstrip("\n"))
        if classical_wrap_liga:
            lines.append("  lookup CLASSICAL_WRAP;")
        # Toneful dual overlays (in body_ext) before Hangul-like dual liga.
        lines.extend(body_ext)
        lines.extend(classical_dual_block)
        lines.extend(body_dual)
        lines.append(f"}} {feat};")
    fea_text = "\n".join(lines) + "\n"
    # GDEF will mark every glyph as base; IgnoreMarks/mark-filtering must not appear.
    if "lookupflag" in fea_text.lower():
        raise AssertionError(
            "generated FEA contains lookupflag; unsafe once GDEF classifies all glyphs as base"
        )
    return fea_text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice", type=Path, default=PKG / "engine" / "full.json")
    ap.add_argument("-o", type=Path, default=PKG / "dist" / "full" / "jcz.fea")
    args = ap.parse_args()
    sl = json.loads(args.slice.read_text(encoding="utf-8"))
    fea = generate_fea(
        sl["consonants"], sl["finals"], sl["semanophores"],
        sl.get("templates"), sl.get("wrap_classes"),
        sl.get("unary_mark"),
        sl.get("tones"),
    )
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(fea, encoding="utf-8")
    print("wrote", args.o, "bytes", len(fea))


if __name__ == "__main__":
    main()
