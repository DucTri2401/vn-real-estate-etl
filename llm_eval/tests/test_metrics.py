import math

import pytest

from llm_eval.metrics import (
    bootstrap_indices, confusion, cost_usd, f1_difference, score_interval, scores,
)

# Tính tay: 2 bắt đúng, 1 báo nhầm, 2 bỏ sót, 3 cho qua đúng
ACTUAL = [1, 1, 1, 1, 0, 0, 0, 0]
PREDICTED = [1, 1, 0, 0, 1, 0, 0, 0]


def test_confusion_matrix():
    assert confusion(ACTUAL, PREDICTED) == {"tp": 2, "fp": 1, "fn": 2, "tn": 3}


def test_scores_match_hand_calculation():
    result = scores(ACTUAL, PREDICTED)
    assert result["precision"] == pytest.approx(2 / 3)
    assert result["recall"] == pytest.approx(2 / 4)
    assert result["f1"] == pytest.approx(4 / 7)
    assert result["fpr"] == pytest.approx(1 / 4)


def test_perfect_prediction():
    assert scores(ACTUAL, ACTUAL) == {"precision": 1, "recall": 1, "f1": 1, "fpr": 0}


def test_nothing_flagged_gives_undefined_precision():
    result = scores(ACTUAL, [0] * 8)
    assert math.isnan(result["precision"])
    assert result["recall"] == 0


def test_weights_lower_precision_when_normal_listings_are_common():
    weights = [1, 1, 1, 1, 100, 100, 100, 100]
    result = scores(ACTUAL, PREDICTED, weights)
    assert result["precision"] == pytest.approx(2 / 102)
    assert result["recall"] == pytest.approx(2 / 4)


def test_bootstrap_keeps_stratum_sizes():
    strata = ["a"] * 3 + ["b"] * 5
    for indices in bootstrap_indices(strata, n_rounds=20):
        assert (indices < 3).sum() == 3
        assert (indices >= 3).sum() == 5


def test_interval_contains_the_estimate():
    indices = bootstrap_indices(["all"] * 80, n_rounds=300)
    low, high = score_interval("recall", ACTUAL * 10, PREDICTED * 10, indices)
    assert low < 0.5 < high


def test_same_method_has_zero_difference():
    indices = bootstrap_indices(["all"] * 8, n_rounds=20)
    assert f1_difference(ACTUAL, PREDICTED, PREDICTED, indices) == (0, (0, 0))


def test_cost():
    assert cost_usd(1_000_000, 100_000, 0.30, 2.50) == pytest.approx(0.55)
