from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import yaml

import pytest

from src.stimuli import _grating_channel, _rgb_texture
from src.utils import decode_condition, summarize_report_sequence, summarize_trials, validate_profile


STIMULUS = {"left_orientation_deg": -60.0, "right_orientation_deg": 60.0}
KEYS = {"f": "left_tilt", "j": "right_tilt", "space": "mixed"}


def test_texture_preserves_dark_half_and_vertical_axis():
    red = np.array([[.1, .5], [.9, .6]])
    cyan = 1 - red
    mask = np.array([[True, True], [True, False]])
    rgb = np.asarray(_rgb_texture(red, cyan, mask))
    np.testing.assert_array_equal(rgb[0, 1], [0, 0, 0])
    np.testing.assert_allclose(rgb[1, 0], [25.5, 229.5, 229.5], atol=.51)
    np.testing.assert_allclose(rgb[0, 0], [229.5, 25.5, 25.5], atol=.51)
    np.testing.assert_array_equal(rgb[1, 1], [128, 128, 128])


def test_decode_condition_swaps_only_color_orientation_mapping() -> None:
    first = decode_condition("red_left_cyan_right", STIMULUS)
    second = decode_condition("red_right_cyan_left", STIMULUS)
    assert (first.red_orientation_deg, first.cyan_orientation_deg) == (-60.0, 60.0)
    assert (second.red_orientation_deg, second.cyan_orientation_deg) == (60.0, -60.0)


def test_report_summary_collapses_duplicates_and_tracks_mixed_intervals() -> None:
    result = summarize_report_sequence(
        ["f", "f", "space", "j", "f"],
        [1.0, 1.2, 2.0, 3.5, 5.0],
        KEYS,
        10.0,
    )
    assert result["report_count"] == 5
    assert result["unique_state_count"] == 4
    assert result["alternation_count"] == 2
    assert result["alternation_rate_per_min"] == pytest.approx(12.0)
    intervals = json.loads(result["dominance_intervals_json"])
    assert [item["state"] for item in intervals] == ["left_tilt", "mixed", "right_tilt"]
    assert result["outcome"] == "reported"


def test_no_report_is_retained_without_imputation() -> None:
    result = summarize_report_sequence([], [], KEYS, 120.0)
    assert result["outcome"] == "no_report"
    assert result["report_count"] == 0
    assert result["alternation_rate_per_min"] == 0.0


def test_session_summary_uses_exposure_time() -> None:
    result = summarize_trials(
        [
            {"report_count": 4, "alternation_count": 2, "rivalry_duration_s": 120.0},
            {"report_count": 5, "alternation_count": 3, "rivalry_duration_s": 120.0},
        ]
    )
    assert result == {"report_count": 9, "alternation_count": 5, "alternation_rate": 1.25}


def test_invalid_pairs_and_deadline_cannot_extend_intervals():
    result = summarize_report_sequence(
        ["j", "f", "f", "space", "f", "j", "f", "bad", "j", "f"],
        [3, 1, 2, None, float("nan"), 4, -1, 1, float("inf")], KEYS, 4,
    )
    assert result["excluded_report_count"] == 7
    assert json.loads(result["report_sequence_json"]) == ["f", "f", "j"]
    assert result["analyzable_time_s"] == 2
    assert result["median_left_dominance_s"] == 2
    assert result["left_predominance"] == 1
    assert result["alternation_rate_per_min"] == 15


def test_empty_and_repeated_reports_have_no_estimable_fractions():
    for keys in ([], ["f"], ["f", "f"]):
        result = summarize_report_sequence(keys, [1, 2][:len(keys)], KEYS, 4)
        assert result["left_predominance"] is result["right_predominance"] is result["mixed_fraction"] is None
        assert result["alternation_count"] == 0
        assert result["report_count"] == len(keys)


@pytest.mark.parametrize("tilt", [-60, 60])
def test_channel_is_constant_along_stripe_and_peaks_a_quarter_cycle_across(tilt):
    theta = np.radians(tilt)
    # Unit tangent of a signed tilt from vertical, then the normal at 1/8 degree.
    x = np.array([np.sin(theta), np.cos(theta) / 8])
    y = np.array([np.cos(theta), -np.sin(theta) / 8])
    channel = _grating_channel(x, y, orientation_deg=tilt, spatial_frequency_cpd=2, contrast=.8, gain=1)
    np.testing.assert_allclose(channel, [.5, .9])


def test_profiles_and_human_isolation():
    root = Path(__file__).resolve().parents[1] / "config"
    for suffix, mode in [("", "human"), ("_qa", "qa"), ("_scripted_sim", "sim"), ("_sampler_sim", "sim")]:
        config = yaml.safe_load((root / f"config{suffix}.yaml").read_text("utf8"))
        validate_profile(config, mode)
        for wrong in {"qa", "human", "sim"} - {mode}:
            with pytest.raises(ValueError):
                validate_profile(config, wrong)
        if mode != "human":
            assert not config[mode]["enable_scaling"]
        config["task"]["conditions"].reverse()
        with pytest.raises(ValueError):
            validate_profile(config, mode)
