from __future__ import annotations

import json
import math
import statistics
from dataclasses import dataclass
from typing import Any, Iterable


def validate_profile(raw: dict, mode: str) -> None:
    profiles = {key for key in ("qa", "sim") if key in raw}
    if mode not in ("human", "qa", "sim") or profiles != (set() if mode == "human" else {mode}):
        raise ValueError("The rivalry profile does not match the selected mode")
    task = raw["task"]
    blocks = 2 if mode == "human" else 1
    labels = ["red_left_cyan_right", "red_right_cyan_left"]
    if (task["total_blocks"], task["trial_per_block"], task["total_trials"]) != (blocks, 2, blocks * 2):
        raise ValueError("Unexpected rivalry block size")
    if task["conditions"] != labels or task["condition_weights"] != dict.fromkeys(labels, 1):
        raise ValueError("Each block must present both orientation mappings once")
    if task["report_keys"] != {"left_tilt": "f", "right_tilt": "j", "mixed": "space"}:
        raise ValueError("Report keys must agree with the instructions")
    if not 0 < task["alignment_contrast"] < task["rivalry_stimulus"]["contrast"] <= 1:
        raise ValueError("Alignment must precede a visible increase in grating contrast")
    if mode == "human" and raw["timing"] != dict(
        alignment_duration=2, practice_duration=12, rivalry_duration=120, iti_duration=2
    ):
        raise ValueError("Unexpected human rivalry timing")


@dataclass(frozen=True)
class RivalryCondition:
    label: str
    red_orientation_deg: float
    cyan_orientation_deg: float


def decode_condition(label: str, stimulus_config: dict[str, Any]) -> RivalryCondition:
    left = float(stimulus_config["left_orientation_deg"])
    right = float(stimulus_config["right_orientation_deg"])
    if label == "red_left_cyan_right":
        return RivalryCondition(label=label, red_orientation_deg=left, cyan_orientation_deg=right)
    if label == "red_right_cyan_left":
        return RivalryCondition(label=label, red_orientation_deg=right, cyan_orientation_deg=left)
    raise ValueError(f"Unknown binocular-rivalry condition: {label!r}")


def _paired_reports(
    responses: Iterable[Any],
    response_times: Iterable[Any],
    key_to_state: dict[str, str],
) -> list[tuple[str, float]]:
    paired: list[tuple[str, float]] = []
    for key, raw_time in zip(responses, response_times):
        state = key_to_state.get(str(key))
        if state is None:
            continue
        try:
            time_s = float(raw_time)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(time_s) or time_s < 0 or isinstance(raw_time, bool):
            continue
        paired.append((state, time_s))
    paired.sort(key=lambda item: item[1])
    return paired


def clean_report_sequence(
    responses: Iterable[Any],
    response_times: Iterable[Any],
    key_to_state: dict[str, str],
) -> list[tuple[str, float]]:
    cleaned: list[tuple[str, float]] = []
    for state, time_s in _paired_reports(responses, response_times, key_to_state):
        if cleaned and cleaned[-1][0] == state:
            continue
        cleaned.append((state, time_s))
    return cleaned


def summarize_report_sequence(
    responses: Iterable[Any],
    response_times: Iterable[Any],
    key_to_state: dict[str, str],
    trial_duration_s: float,
) -> dict[str, Any]:
    if not math.isfinite(trial_duration_s) or trial_duration_s <= 0:
        raise ValueError("Report window must be finite and positive")
    keys, times = list(responses), list(response_times)
    # Keep every valid event, including repeated states. The original event
    # arrays remain in the StimUnit columns for inspection of excluded pairs.
    paired = [(s, t) for s, t in _paired_reports(keys, times, key_to_state) if t < trial_duration_s]
    state_to_key = {state: key for key, state in key_to_state.items()}
    raw_keys = [state_to_key[s] for s, _ in paired]
    raw_times = [t for _, t in paired]
    cleaned = clean_report_sequence(raw_keys, raw_times, key_to_state)
    intervals = [
        {"state": state, "onset_s": onset, "offset_s": next_onset, "duration_s": next_onset - onset}
        for (state, onset), (_, next_onset) in zip(cleaned, cleaned[1:])
        if next_onset > onset
    ]

    durations: dict[str, list[float]] = {"left_tilt": [], "right_tilt": [], "mixed": []}
    for interval in intervals:
        durations[interval["state"]].append(float(interval["duration_s"]))

    alternations = 0
    previous_dominant: str | None = None
    for state, _ in cleaned:
        if state == "mixed":
            continue
        if previous_dominant is not None and state != previous_dominant:
            alternations += 1
        previous_dominant = state

    analyzable_time = sum(item["duration_s"] for item in intervals)
    state_time = {state: sum(values) for state, values in durations.items()}
    predominance = {
        state: (value / analyzable_time if analyzable_time > 0 else None)
        for state, value in state_time.items()
    }
    medians = {
        state: (statistics.median(values) if values else None)
        for state, values in durations.items()
    }
    duration_minutes = max(float(trial_duration_s), 0.0) / 60.0
    return {
        "report_count": len(raw_keys),
        "excluded_report_count": max(len(keys), len(times)) - len(raw_keys),
        "unique_state_count": len(cleaned),
        "report_sequence_json": json.dumps(raw_keys, ensure_ascii=False),
        "response_times_json": json.dumps(raw_times, ensure_ascii=False),
        "clean_sequence_json": json.dumps(cleaned, ensure_ascii=False),
        "dominance_intervals_json": json.dumps(intervals, ensure_ascii=False),
        "alternation_count": alternations,
        "alternation_rate_per_min": alternations / duration_minutes if duration_minutes > 0 else 0.0,
        "analyzable_time_s": analyzable_time,
        "left_predominance": predominance["left_tilt"],
        "right_predominance": predominance["right_tilt"],
        "mixed_fraction": predominance["mixed"],
        "median_left_dominance_s": medians["left_tilt"],
        "median_right_dominance_s": medians["right_tilt"],
        "median_mixed_s": medians["mixed"],
        "outcome": "reported" if raw_keys else "no_report",
    }


def summarize_trials(rows: Iterable[dict[str, Any]]) -> dict[str, float | int]:
    data = list(rows)
    report_count = sum(int(row.get("report_count", 0) or 0) for row in data)
    alternation_count = sum(int(row.get("alternation_count", 0) or 0) for row in data)
    total_duration_s = sum(float(row.get("rivalry_duration_s", 0.0) or 0.0) for row in data)
    duration_minutes = total_duration_s / 60.0
    return {
        "report_count": report_count,
        "alternation_count": alternation_count,
        "alternation_rate": alternation_count / duration_minutes if duration_minutes > 0 else 0.0,
    }
