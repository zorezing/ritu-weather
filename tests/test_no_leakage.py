"""Leakage guardrails.

Rule: no feature may use information from after the forecast issue time.
Add a concrete test here for every new feature family in Phase 0/1.
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evaluate import persistence  # noqa: E402


def test_persistence_uses_only_past():
    truth = pd.Series([10.0, 11.0, 12.0, 13.0, 14.0])
    fcst = persistence(truth, lead_hours=2)
    # persistence(t) must equal truth(t - lead); first `lead` values are NaN.
    assert fcst.isna().iloc[:2].all()
    assert fcst.iloc[2:].tolist() == [10.0, 11.0, 12.0]
    # Changing future truth must not change earlier persistence values.
    truth2 = truth.copy()
    truth2.iloc[4] = 999.0
    fcst2 = persistence(truth2, lead_hours=2)
    assert fcst2.iloc[:4].equals(fcst.iloc[:4])
