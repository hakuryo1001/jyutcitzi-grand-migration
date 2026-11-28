JYUTCITZI COMPONENT REFERENCE INVENTORIES — UTF-8 JSON

Each JSON file corresponds to one source or explicitly named source-derived inventory.
Each records[] array preserves the source's indexing wherever possible.

Fully populated reference files:
- HanziFeed_semantic_94.json — 94 semantic components
- Kangxi_radicals_214.json — Unicode Kangxi radicals
- Unicode_CJK_Radicals_Supplement_115.json — 115 Unicode radicals/variants
- Shuowen_Jiezi_radicals_540.json — Shuowen radicals
- GF0011_2009_principal_201.json — 201 dictionary radicals
- GF0011_2009_associated_forms_transcribed_83.json — 83 explicit associated forms
- GF0014_2009_components_514.json — 514 indexed component rows
- GF3001_1997_components_560.json — 560 indexed glyph rows (text-layer glyph caveats)
- Taiwan_CNS11643_component_reference_517.json — 517 reconstructed indexed reference glyphs; mostly PUA
- CJKVI_ids_analysis_component_candidates_2461.json — unique IDS operands from CJKVI analysis file

Incomplete sources represented ONLY by metadata (*_SOURCE_ONLY.json):
- CJKVI main ids.txt, 2 MB
- BabelStone IDS.TXT, 3 MB
- Taiwan CNS11643 full decomposition mapping, 2 MB

To download those actual large sources and obtain ALL original rows as separate
JSON files, run the included program from a machine with internet access:
    python3 download_and_complete_sources.py

The completion script also obtains full GF0011 and GF0014 transcriptions with
labels/group IDs and a 517-record CNS component reference with official mappings.

IMPORTANT:
- A visually distinct glyph may collapse to the same Unicode character,
  especially in PDF text extraction (GF3001).
- Some GF0014 records use {IDS description} instead of a single character.
- Taiwan CNS11643 component glyphs use font-dependent Private Use Area points.
- 'IDS operand' means structural terminal in a description, NOT semanophore.
- Do not silently normalize variant glyphs using NFKC when comparing.
