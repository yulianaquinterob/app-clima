import pytest
from fastapi import HTTPException

from backend.app.utils.weather_helpers import describe_weather_code, validate_city_name


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (0, "Despejado"),
        (2, "Parcialmente nublado"),
        (61, "Lluvia ligera"),
        (95, "Tormenta eléctrica"),
        (-1, "Condición meteorológica desconocida"),
        (999, "Condición meteorológica desconocida"),
    ],
)
def test_describe_weather_code(code: int, expected: str) -> None:
    assert describe_weather_code(code) == expected


@pytest.mark.parametrize(
    ("raw_city", "expected"),
    [
        ("Bogotá", "Bogotá"),
        ("  Ciudad   de   México  ", "Ciudad de México"),
        ("São Paulo", "São Paulo"),
        ("Saint-Jean", "Saint-Jean"),
        ("L'Aquila", "L'Aquila"),
        ("St. Louis", "St. Louis"),
        ("bOgOtÁ", "bOgOtÁ"),
        ("A" * 100, "A" * 100),
        ("東京", "東京"),
        ("Łódź", "Łódź"),
        ("München", "München"),
    ],
)
def test_validate_city_name_valid(raw_city: str, expected: str) -> None:
    assert validate_city_name(raw_city) == expected


@pytest.mark.parametrize(
    "invalid_city",
    [
        "",
        "   ",
        "a",
        "A" * 101,
        "A" * 500,
        "12345",
        "Bogotá123",
        "---",
        "...",
        "Bogotá@!",
        "<script>alert(1)</script>",
    ],
)
def test_validate_city_name_invalid(invalid_city: str) -> None:
    with pytest.raises(HTTPException) as exc_info:
        validate_city_name(invalid_city)
    assert exc_info.value.status_code == 400


def test_log_weather_response() -> None:
    from backend.app.utils import weather_helpers

    weather_helpers.log_weather_response(
        "Bogotá",
        {"temperature_c": 16.5, "humidity_percent": 78, "wind_speed_kmh": 7.2},
        from_cache=False,
    )
    assert weather_helpers.LOG_FILE.exists()
    content = weather_helpers.LOG_FILE.read_text(encoding="utf-8")
    assert "city=Bogotá | source=api | temp=16.5C" in content
