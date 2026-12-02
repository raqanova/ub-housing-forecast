import numpy as np
import pandas as pd
import pytest

from common import DataError, chain, choose_weight, month_to_quarter, pick
from fetch_data import add_period, jsonstat_to_frame
from location_model import haversine_km, num


def test_add_period_normalises_nso_labels():
    df = pd.DataFrame({"Month": ["2025-3", "2025-03", "22026-08"], "value": [1, 2, 3]})
    assert add_period(df)["period"].tolist() == ["2025-03", "2025-03", "2026-08"]

    q = pd.DataFrame({"Quarter": ["2024-1", "2024-04"], "value": [1, 2]})
    assert add_period(q)["period"].tolist() == ["2024-Q1", "2024-Q4"]


def test_jsonstat_to_frame_dense_and_sparse():
    js = {
        "id": ["A", "Month"],
        "size": [2, 2],
        "dimension": {
            "A": {"label": "A", "category": {"index": {"x": 0, "y": 1}, "label": {"x": "X", "y": "Y"}}},
            "Month": {"label": "Month", "category": {"index": ["2024-01", "2024-02"]}},
        },
        "value": [1, None, 3, 4],
    }
    df = jsonstat_to_frame(js)
    assert df.columns.tolist() == ["A", "Month", "value"]
    assert df["A"].tolist() == ["X", "X", "Y", "Y"]
    assert df["value"].isna().sum() == 1

    js["value"] = {"0": 1, "3": 4}
    assert jsonstat_to_frame(js)["value"].tolist()[3] == 4


def test_pick_respects_leading_spaces():
    df = pd.DataFrame({"period": ["2024-01", "2024-01"], "Indicators": [" USD", "  USD"], "value": [3400.0, 3410.0]})
    assert pick(df, "fx", Indicators=" USD").iloc[0] == 3400.0
    assert pick(df, "fx", Indicators="  USD").iloc[0] == 3410.0
    with pytest.raises(DataError):
        pick(df, "fx", Indicators="EUR")
    with pytest.raises(DataError):
        pick(df, "fx", Indicators="USD")  # stripped match is not unique


def test_chain_rescales_older_segment():
    old = pd.Series([50.0, 100.0], index=["2022-12", "2023-01"])
    new = pd.Series([1.0, 1.1], index=["2023-01", "2023-02"])
    out = chain({"old": old, "new": new})
    assert out.to_dict() == pytest.approx({"2022-12": 0.5, "2023-01": 1.0, "2023-02": 1.1})


def test_month_to_quarter():
    assert month_to_quarter(pd.Index(["2024-01", "2024-12"])).tolist() == ["2024-Q1", "2024-Q4"]


def test_choose_weight():
    past = pd.DataFrame({"fast": np.arange(10.0), "slow": np.zeros(10), "actual": np.arange(10.0)})
    assert choose_weight(past, "fast", "slow") == 1.0
    assert choose_weight(past.head(3), "fast", "slow") == 0.5


def test_location_helpers():
    assert haversine_km(47.9189, 106.9176) == pytest.approx(0.0)
    assert haversine_km(47.9189 + 1 / 111.2, 106.9176) == pytest.approx(1.0, rel=0.01)
    assert num(pd.Series(["83 м²", "2-р", "abc"])).tolist()[:2] == [83.0, 2.0]
