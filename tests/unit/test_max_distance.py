import pytest
from drone import max_distance_km, plan_delivery   # plan_delivery: used in Step 11


@pytest.mark.parametrize("payload, headwind, expected", [
    (2, 0, 22.50),     # 2 kg, no wind: 22.50 km
    (0, 0, 27.00),     # 0 kg, no wind: 27.00 km
    (3, 0, 20.77),     # 3 kg, no wind: 20.77 km
    (2, 5.0, 18.95),   # 2 kg, no wind: 5 18.95 km
    (3, 10.0, 10.00),  # 3 kg, no wind: 10 10.00 km
])
def test_sc6_examples_from_spec(payload, headwind, expected):
    result = max_distance_km(payload, headwind)           # the function is not written yet
    assert result == pytest.approx(expected, abs=0.01)   # equal, up to 0.01


def test_sc6_edge_of_feasible():
    d = max_distance_km(1, 0)                       # 1 kg, no wind: not a row of the table
    assert plan_delivery(d - 0.01, 1).feasible      # a bit under d: feasible
    assert not plan_delivery(d + 0.1, 1).feasible   # 0.1 km more: not feasible


@pytest.mark.parametrize("payload, headwind", [
    (3.5, 0), (-1, 0),     # SC3: over 3 kg, under 0 kg
    (2, 15), (2, -5),      # SC4: 15 m/s and above, under 0
])
def test_sc6_refuses_bad_input(payload, headwind):
    with pytest.raises(ValueError):                 # passes only if this error happens
        max_distance_km(payload, headwind)
