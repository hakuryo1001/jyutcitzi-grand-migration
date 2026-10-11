# E1 backend bake-off

Arms: **B0** affine Source Han, **B1** affine+offset, **B2** KAGE, **B1K** B1 on KAGE outlines.

Judge each against its own backend's unscaled reference. Prefer B1 on a tie.

```bash
python3 lab/experiments/E1/run.py
```
