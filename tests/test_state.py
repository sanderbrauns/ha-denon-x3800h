"""Unit tests for Denon AVR-X3800H state models and value encoding/decoding."""

from __future__ import annotations

import pytest

from custom_components.denon_x3800h.state import (
    ReceiverState,
    ZoneState,
    decode_denon_trim_db,
    decode_denon_volume,
    encode_denon_trim_db,
    encode_denon_volume,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("00", 0.0),
        ("45", 45.0),
        ("455", 45.5),
        ("80", 80.0),
        ("98", 98.0),
        ("44.5", 44.5),
        ("-35.5", 44.5),
        ("0.0", 80.0),
        ("--", None),
        ("OFF", None),
        ("", None),
    ],
)
def test_decode_denon_volume(raw: str, expected: float | None) -> None:
    assert decode_denon_volume(raw) == expected


@pytest.mark.parametrize(
    ("val", "half", "expected"),
    [
        (0.0, True, "00"),
        (5.0, True, "05"),
        (5.5, True, "055"),
        (45.0, True, "45"),
        (45.5, True, "455"),
        (45.5, False, "46"),
        (120.0, True, "98"),
        (-5.0, True, "00"),
    ],
)
def test_encode_denon_volume(val: float, half: bool, expected: str) -> None:
    assert encode_denon_volume(val, allow_half_step=half) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("50", 0.0),
        ("505", 0.5),
        ("495", -0.5),
        ("38", -12.0),
        ("62", 12.0),
        ("385", -11.5),
        ("00", None),
        ("OFF", None),
        ("-3.5", -3.5),
    ],
)
def test_decode_denon_trim_db(raw: str, expected: float | None) -> None:
    assert decode_denon_trim_db(raw) == expected


@pytest.mark.parametrize(
    ("db", "expected"),
    [
        (0.0, "50"),
        (0.5, "505"),
        (-0.5, "495"),
        (-12.0, "38"),
        (12.0, "62"),
        (-15.0, "38"),
        (20.0, "62"),
    ],
)
def test_encode_denon_trim_db(db: float, expected: str) -> None:
    assert encode_denon_trim_db(db) == expected


def test_zone_state_volume_properties() -> None:
    z = ZoneState(zone=1, volume_raw=40.0, max_volume_raw=80.0)
    assert z.volume_level == 0.5
    assert z.volume_db == -40.0

    z.volume_raw = 80.5
    assert z.volume_db == 0.5
    assert z.volume_level == 1.0  # clamped when exceeding MVMAX


def test_receiver_state_sources() -> None:
    state = ReceiverState()
    state.sources["SAT/CBL"] = "Apple TV 4K"
    state.deleted_sources.add("DVD")

    available = state.available_sources()
    assert "DVD" not in available
    assert available["SAT/CBL"] == "Apple TV 4K"
    assert state.source_label("SAT/CBL") == "Apple TV 4K"
    assert state.source_code_for_label("Apple TV 4K") == "SAT/CBL"
    assert state.source_code_for_label("apple tv 4k") == "SAT/CBL"
    assert state.source_code_for_label("BD") == "BD"

    # Active source is never filtered out even if marked deleted
    state.zones[1].source_code = "DVD"
    assert "DVD" in state.available_sources(zone=1)
    assert "DVD" not in state.available_sources(zone=2)
    assert "SOURCE" in state.available_sources(zone=2)
    assert state.source_code_for_label("Main Zone Source") == "SOURCE"
