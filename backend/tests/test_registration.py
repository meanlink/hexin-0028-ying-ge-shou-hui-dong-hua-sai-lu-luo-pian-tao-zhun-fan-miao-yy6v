import numpy as np
import pytest

from domain import pca_alignment
from domain.redraws import _plan


def reference(n=7, seed=3):
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n):
        drift, sway = rng.normal(0, 0.7), rng.normal(0, 0.3)
        row = []
        for _corner in range(4):
            row += [drift + 0.3 * sway + rng.normal(0, 0.02),
                    0.15 * drift + sway + rng.normal(0, 0.02)]
        rows.append(row)
    return rows


def capture(warp=None, seed=9):
    rng = np.random.default_rng(seed)
    drift, sway = rng.normal(0, 0.7), rng.normal(0, 0.3)
    corners = [[drift + 0.3 * sway + rng.normal(0, 0.02),
                0.15 * drift + sway + rng.normal(0, 0.02)] for _ in range(4)]
    for corner, (dx, dy) in (warp or {}).items():
        index = ("nw", "ne", "sw", "se").index(corner)
        corners[index][0] += dx
        corners[index][1] += dy
    return [value for corner in corners for value in corner]


def scaled(rows, factor):
    return [[factor * value for value in row] for row in rows]


@pytest.mark.parametrize("seed", range(20))
def test_double_resolution_keeps_the_verdict(seed):
    rows = reference(seed=seed)
    sample = capture(seed=100 + seed)
    native = pca_alignment.score(rows, sample, 3, cache_key=("n", seed))
    doubled = pca_alignment.score(scaled(rows, 2), scaled([sample], 2)[0], 6, cache_key=("d", seed))
    assert native["cause"] == doubled["cause"]
    assert native["warped_corners"] == doubled["warped_corners"]


def test_small_drift_passes_and_names_no_corner():
    rows = reference()
    result = pca_alignment.score(rows, capture(), 3, cache_key=("pass",))
    assert result["cause"] == "in_tolerance"
    assert result["warped_corners"] == []


def test_two_warped_corners_are_both_named():
    rows = reference()
    sample = capture({"nw": (2.5, 2.2), "se": (-2.4, 2.5)})
    result = pca_alignment.score(rows, sample, 3, cache_key=("warp",))
    assert result["cause"] == "local_warp"
    assert result["warped_corners"] == ["nw", "se"]


def test_whole_sheet_travel_is_not_mistaken_for_a_single_corner():
    rows = reference()
    sample = [value + (5.0 if index % 2 == 0 else 4.5) for index, value in enumerate(capture())]
    result = pca_alignment.score(rows, sample, 3, cache_key=("travel",))
    assert result["cause"] == "travel_too_large"
    assert result["warped_corners"] == ["nw", "ne", "sw", "se"]


def test_plan_lifts_east_south_first_and_holds_north_west():
    # The southeast corner cracks once its paint dries; the northwest corner
    # continues the next frame's contour and is held for the following pass.
    remaining, current, following = _plan(["nw", "se", "ne"])
    assert remaining == ["se", "nw", "ne"]
    assert current == "se"
    assert following == "nw"


def test_plan_assigns_one_corner_at_a_time():
    remaining, current, following = _plan(["nw"])
    assert remaining == ["nw"]
    assert current == "nw"
    assert following is None
    assert _plan([]) == ([], None, None)
