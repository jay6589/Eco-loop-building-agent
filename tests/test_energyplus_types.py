"""Tests for EnergyPlus input validation that do not require EnergyPlus installed."""

import pytest

from energyplus.types import EnergyPlusPaths


def test_energyplus_paths_reject_missing_inputs(tmp_path) -> None:
    paths = EnergyPlusPaths(
        idf_path=tmp_path / "building.idf",
        weather_path=tmp_path / "weather.epw",
    )

    with pytest.raises(FileNotFoundError, match="IDF"):
        paths.validate()


def test_energyplus_paths_reject_invalid_weather_extension(tmp_path) -> None:
    idf_path = tmp_path / "building.idf"
    weather_path = tmp_path / "weather.csv"
    idf_path.touch()
    weather_path.touch()
    paths = EnergyPlusPaths(idf_path=idf_path, weather_path=weather_path)

    with pytest.raises(ValueError, match=".epw"):
        paths.validate()
