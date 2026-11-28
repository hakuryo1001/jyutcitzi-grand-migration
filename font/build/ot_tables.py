"""GDEF / GPOS helpers so shapers do not fallback-position Mn tone marks."""

from __future__ import annotations

from fontTools.ttLib import newTable
from fontTools.ttLib.tables import otTables as ot
from fontTools.otlLib import builder as otl


# Scripts the johab corpus / neighbouring text may select (tones are Inherited).
DEFAULT_SCRIPTS = ("DFLT", "hani", "latn", "kana", "Hani", "Latn", "Kana")


def install_gdef_gpos(
    font,
    glyph_order: list[str],
    *,
    scripts: tuple[str, ...] | list[str] | None = None,
) -> None:
    """Mark every glyph as base (class 1); add a no-op GPOS under mark/mkmk/kern.

    Engines that key fallback mark positioning on GPOS presence (or on a `mark`
    feature) then leave our pre-placed tone ink alone.
    """
    scripts = tuple(scripts) if scripts else DEFAULT_SCRIPTS
    # Normalize to 4-char OT tags.
    tags: list[str] = []
    for s in scripts:
        t = (s + "    ")[:4]
        if t not in tags:
            tags.append(t)
    for t in ("DFLT", "hani"):
        if t not in tags:
            tags.insert(0, t)

    gdef = newTable("GDEF")
    gdef.table = ot.GDEF()
    gdef.table.Version = 0x00010000
    cd = ot.GlyphClassDef()
    cd.classDefs = {n: 1 for n in glyph_order if n != ".notdef"}
    gdef.table.GlyphClassDef = cd
    gdef.table.AttachList = None
    gdef.table.LigCaretList = None
    gdef.table.MarkAttachClassDef = None
    font["GDEF"] = gdef

    # Trivial SinglePos on space (or .notdef) — zero adjustment.
    target = "space" if "space" in glyph_order else ".notdef"
    reverse = {n: i for i, n in enumerate(glyph_order)}
    sub = otl.buildSinglePosSubtable(
        {target: otl.buildValue({"XAdvance": 0})},
        reverse,
    )
    lookup = ot.Lookup()
    lookup.LookupType = 1
    lookup.LookupFlag = 0
    lookup.SubTable = [sub]
    lookup.SubTableCount = 1

    gpos = newTable("GPOS")
    gpos.table = ot.GPOS()
    gpos.table.Version = 0x00010000
    gpos.table.LookupList = ot.LookupList()
    gpos.table.LookupList.Lookup = [lookup]
    gpos.table.LookupList.LookupCount = 1

    feature_tags = ("mark", "mkmk", "kern")
    records = []
    for i, tag in enumerate(feature_tags):
        feat = ot.Feature()
        feat.FeatureParams = None
        feat.LookupListIndex = [0]
        feat.LookupCount = 1
        fr = ot.FeatureRecord()
        fr.FeatureTag = tag
        fr.Feature = feat
        records.append(fr)
    gpos.table.FeatureList = ot.FeatureList()
    gpos.table.FeatureList.FeatureRecord = records
    gpos.table.FeatureList.FeatureCount = len(records)

    script_records = []
    for stag in tags:
        ls = ot.LangSys()
        ls.LookupOrder = None
        ls.ReqFeatureIndex = 0xFFFF
        ls.FeatureIndex = list(range(len(feature_tags)))
        ls.FeatureCount = len(feature_tags)
        sc = ot.Script()
        sc.DefaultLangSys = ls
        sc.LangSysRecord = []
        sc.LangSysCount = 0
        sr = ot.ScriptRecord()
        sr.ScriptTag = stag
        sr.Script = sc
        script_records.append(sr)
    gpos.table.ScriptList = ot.ScriptList()
    gpos.table.ScriptList.ScriptRecord = script_records
    gpos.table.ScriptList.ScriptCount = len(script_records)
    font["GPOS"] = gpos
