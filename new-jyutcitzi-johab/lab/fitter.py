"""Fit L1/L2 parameters from accepted adjustments (E2–E5)."""

def fit_stub(adjustments: list[dict]) -> dict:
    """Return suggested L1/L2 params; real fitter lands with E2 data."""
    return {"model": "equal-split", "from_adjustments": len(adjustments)}
