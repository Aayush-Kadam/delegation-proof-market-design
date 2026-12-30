import copy
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("check_m11_reproduction", ROOT / "scripts/check_m11_reproduction.py")
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


@pytest.fixture
def frozen():
    return json.loads((ROOT / "results/m11/constant_alpha_certificate.json").read_text())


def test_original_certificate_is_accepted_by_full_resolution_gate(frozen):
    checker.compare_reproduction(copy.deepcopy(frozen), frozen)


def test_coarse_diagnostic_cannot_count_as_original_certificate(frozen):
    candidate = copy.deepcopy(frozen)
    candidate["alpha_subintervals"] = 50
    with pytest.raises(AssertionError, match="10,000"):
        checker.compare_reproduction(candidate, frozen)


def test_uncertified_and_failed_property_cannot_pass(frozen):
    candidate = copy.deepcopy(frozen)
    candidate["checks"]["revenue_strictly_increasing"] = False
    with pytest.raises(AssertionError, match="Every original"):
        checker.compare_reproduction(candidate, frozen)
    candidate = copy.deepcopy(frozen)
    candidate["certified"] = False
    with pytest.raises(AssertionError, match="not certified"):
        checker.compare_reproduction(candidate, frozen)


def test_derived_certificate_bounds_cannot_be_overridden_by_true_flags(frozen):
    candidate = copy.deepcopy(frozen)
    candidate["revenue_derivative"][0] = "-0.01"
    with pytest.raises(AssertionError, match="sign enclosure"):
        checker.compare_reproduction(candidate, frozen)


def test_unexplained_difference_from_frozen_certificate_fails(frozen):
    candidate = copy.deepcopy(frozen)
    candidate["R0"][0] = "0.1"
    with pytest.raises(AssertionError, match="differs"):
        checker.compare_reproduction(candidate, frozen)
