import pytest
from pydantic import ValidationError

from backend.app.schemas.weather_schema import ErrorResponse, WeatherResponse


def test_weather_response_valid() -> None:
    model = WeatherResponse(
        city="Bogotá",
        country="Colombia",
        temperature_c=16.5,
        apparent_temperature_c=15.8,
        humidity_percent=78,
        precipitation_mm=0.0,
        wind_speed_kmh=7.2,
        temp_max_c=19.4,
        temp_min_c=9.8,
        weather_code=2,
        description="Parcialmente nublado",
    )
    assert model.city == "Bogotá"
    assert model.country == "Colombia"
    assert model.temperature_c == 16.5
    assert model.humidity_percent == 78


def test_weather_response_optional_country() -> None:
    model = WeatherResponse(
        city="Singapur",
        temperature_c=30.0,
        apparent_temperature_c=34.0,
        humidity_percent=80,
        precipitation_mm=1.2,
        wind_speed_kmh=10.0,
        temp_max_c=32.0,
        temp_min_c=26.0,
        weather_code=0,
        description="Despejado",
    )
    assert model.country is None


def test_weather_response_invalid_type() -> None:
    with pytest.raises(ValidationError):
        WeatherResponse(
            city="Bogotá",
            temperature_c="no-es-numero",  # type: ignore[arg-type]
            apparent_temperature_c=15.0,
            humidity_percent=70,
            precipitation_mm=0.0,
            wind_speed_kmh=5.0,
            temp_max_c=20.0,
            temp_min_c=10.0,
            weather_code=0,
            description="Despejado",
        )


def test_error_response_valid() -> None:
    err = ErrorResponse(detail="Ciudad no encontrada")
    assert err.detail == "Ciudad no encontrada"
