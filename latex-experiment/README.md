# Architecture reader

From the repo root:

```bash
python latex-experiment/tools/emit_specimens.py   # clusters; also refreshes geometry.tex
python latex-experiment/tools/emit_geometry.py    # layout-only; emit_specimens calls this too
python latex-experiment/tools/emit_forgers.py     # census, 言, grids, class regions, specimen pairs
cd latex-experiment
xelatex -output-directory=out jyutcitzi-architecture.tex
xelatex -output-directory=out jyutcitzi-architecture.tex
```

The built book is `out/jyutcitzi-architecture.pdf`. See [wiki/build.md](../wiki/build.md).
