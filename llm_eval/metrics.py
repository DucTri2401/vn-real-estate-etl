"""Phần 6: các hàm tính chỉ số. Không đọc file, không gọi API, nên dễ kiểm tra bằng unit test.

actual, predicted: mảng True/False (True = bất thường). weights: mỗi tin đại diện cho bao nhiêu tin thật.
"""
import numpy as np


def confusion(actual, predicted, weights=None):
    actual, predicted = np.asarray(actual, dtype=bool), np.asarray(predicted, dtype=bool)
    weights = np.ones(len(actual)) if weights is None else np.asarray(weights, dtype=float)
    return {
        "tp": weights[actual & predicted].sum(),    # bất thường, bắt được
        "fp": weights[~actual & predicted].sum(),   # bình thường, báo nhầm
        "fn": weights[actual & ~predicted].sum(),   # bất thường, bỏ sót
        "tn": weights[~actual & ~predicted].sum(),  # bình thường, cho qua đúng
    }


def ratio(numerator, denominator):
    return float(numerator / denominator) if denominator else float("nan")


def scores(actual, predicted, weights=None):
    c = confusion(actual, predicted, weights)
    return {
        "precision": ratio(c["tp"], c["tp"] + c["fp"]),
        "recall": ratio(c["tp"], c["tp"] + c["fn"]),
        "f1": ratio(2 * c["tp"], 2 * c["tp"] + c["fp"] + c["fn"]),
        "fpr": ratio(c["fp"], c["fp"] + c["tn"]),
    }


def bootstrap_indices(strata, n_rounds=2000, seed=42):
    """Lấy mẫu lại có hoàn lại trong từng tầng, giữ nguyên số tin mỗi tầng."""
    rng = np.random.default_rng(seed)
    strata = np.asarray(strata)
    groups = [np.flatnonzero(strata == s) for s in np.unique(strata)]
    return [np.concatenate([rng.choice(g, len(g)) for g in groups]) for _ in range(n_rounds)]


def interval(values):
    """Khoảng tin cậy 95%."""
    values = np.asarray(values, dtype=float)
    values = values[~np.isnan(values)]
    if not len(values):
        return float("nan"), float("nan")
    return tuple(float(v) for v in np.percentile(values, [2.5, 97.5]))


def score_interval(metric, actual, predicted, indices, weights=None):
    actual, predicted = np.asarray(actual), np.asarray(predicted)
    weights = np.ones(len(actual)) if weights is None else np.asarray(weights)
    return interval([scores(actual[i], predicted[i], weights[i])[metric] for i in indices])


def f1_difference(actual, first, second, indices):
    """F1(first) - F1(second) và khoảng tin cậy, so trên cùng các tin."""
    actual, first, second = map(np.asarray, (actual, first, second))
    def diff(i):
        return scores(actual[i], first[i])["f1"] - scores(actual[i], second[i])["f1"]
    return diff(np.arange(len(actual))), interval([diff(i) for i in indices])


def cost_usd(input_tokens, output_tokens, input_price, output_price):
    """Giá tính theo USD cho 1 triệu token."""
    return (input_tokens * input_price + output_tokens * output_price) / 1e6
