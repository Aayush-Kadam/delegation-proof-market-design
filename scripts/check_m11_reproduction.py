"""Fail-closed validation of a newly recomputed, original-resolution M11 certificate."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
from pathlib import Path


EXPECTED_CHECKS = {
    "revenue_strictly_increasing",
    "allocation_strictly_decreasing",
    "revenue_at_036_below_midpoint",
    "revenue_at_037_above_midpoint",
    "allocation_at_021_above_midpoint",
    "allocation_at_022_below_midpoint",
}
EXPECTED_WITNESS = {"v": "1/3", "eta_high": "4", "eta_low": "0", "H": 9}


def compare_reproduction(recomputed, frozen):
    if recomputed.get("witness") != EXPECTED_WITNESS:
        raise AssertionError("Canonical M11 witness differs")
    if recomputed.get("alpha_subintervals") != 10_000:
        raise AssertionError("Original 10,000-subinterval resolution required")
    checks = recomputed.get("checks", {})
    if set(checks) != EXPECTED_CHECKS or any(checks[name] is not True for name in EXPECTED_CHECKS):
        raise AssertionError("Every original M11 proof property must pass")
    if recomputed.get("certified") is not True:
        raise AssertionError("Fresh M11 certificate not certified")
    revenue = [Decimal(x) for x in recomputed["revenue_derivative"]]
    allocation = [Decimal(x) for x in recomputed["allocation_derivative"]]
    if not (len(revenue) == len(allocation) == 2 and all(x.is_finite() for x in revenue + allocation)
            and 0 < revenue[0] <= revenue[1] and allocation[0] <= allocation[1] < 0):
        raise AssertionError("M11 derivative sign enclosure fails")
    if recomputed != frozen:
        raise AssertionError("Fresh M11 reproduction differs from the frozen certificate")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--recomputed", type=Path, required=True)
    parser.add_argument("--frozen", type=Path, default=Path("results/m11/constant_alpha_certificate.json"))
    args = parser.parse_args()
    fresh = json.loads(args.recomputed.read_text(encoding="utf-8"))
    stored = json.loads(args.frozen.read_text(encoding="utf-8"))
    compare_reproduction(fresh, stored)
    print("M11: original-resolution fresh certificate verified, all six proof properties pass, frozen semantic JSON exact.")


if __name__ == "__main__":
    main()
