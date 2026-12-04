import asyncio
from typing import Any
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi import HTTPException

from backend.app.services.weather_service import get_weather_by_city


def make_http_response(
    status_code: int,
    json_data: Any = None,
    raw_content: bytes | None = None,
) -> httpx.Response:
    req = httpx.Request("GET", "https://mock.open-meteo.test")
    if raw_content is not None:
        return httpx.Response(status_code, content=raw_content, request=req)
    return httpx.Response(status_code, json=json_data, request=req)


def geo_payload(
    name: str = "Bogotá",
    country: str | None = "Colombia",
    latitude: Any = 4.61,
    longitude: Any = -74.08,
) -> dict[str, Any]:
    return {
        "results": [
            {
                "name": name,
                "country": country,
                "latitude": latitude,
                "longitude": longitude,
            }
        ]
    }


def forecast_payload(
    temperature: Any = 16.5,
    apparent: Any = 15.8,
    humidity: Any = 78,
    precipitation: Any = 0.0,
    wind: Any = 7.2,
    weather_code: Any = 2,
    temp_max: Any = 19.4,
    temp_min: Any = 9.8,
) -> dict[str, Any]:
    return {
        "current": {
            "temperature_2m": temperature,
            "apparent_temperature": apparent,
            "relative_humidity_2m": humidity,
            "precipitation": precipitation,
            "wind_speed_10m": wind,
            "weather_code": weather_code,
        },
        "daily": {
            "temperature_2m_max": [temp_max],
            "temperature_2m_min": [temp_min],
        },
    }


def test_service_success_and_query_params() -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = [
            make_http_response(200, geo_payload(name="Madrid", country="España", latitude=40.42, longitude=-3.70)),
            make_http_response(200, forecast_payload(temperature=22.4, weather_code=0)),
        ]
        result = asyncio.run(get_weather_by_city("Madrid"))

    assert result.city == "Madrid"
    assert result.country == "España"
    assert result.temperature_c == 22.4
    assert result.description == "Despejado"
    assert mock_get.call_count == 2

    forecast_call = mock_get.call_args_list[1]
    params = forecast_call.kwargs["params"]
    assert params["latitude"] == 40.42
    assert params["longitude"] == -3.70
    assert params["temperature_unit"] == "celsius"
    assert params["wind_speed_unit"] == "kmh"


def test_service_ambiguous_city_uses_first_result() -> None:
    ambiguous = {
        "results": [
            {"name": "Córdoba", "country": "Argentina", "latitude": -31.42, "longitude": -64.18},
            {"name": "Córdoba", "country": "España", "latitude": 37.89, "longitude": -4.77},
        ]
    }
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = [
            make_http_response(200, ambiguous),
            make_http_response(200, forecast_payload()),
        ]
        result = asyncio.run(get_weather_by_city("Cordoba"))

    assert result.country == "Argentina"
    assert mock_get.call_args_list[1].kwargs["params"]["latitude"] == -31.42


@pytest.mark.parametrize("geo_data", [{}, {"results": []}])
def test_service_city_not_found_stops_before_forecast(geo_data: dict[str, Any]) -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = make_http_response(200, geo_data)
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(get_weather_by_city("CiudadInexistente"))

    assert exc_info.value.status_code == 404
    assert mock_get.call_count == 1


@pytest.mark.parametrize(
    "bad_geo",
    [
        {"results": [{"name": "Bogotá"}]},
        {"results": [{"name": "Bogotá", "latitude": 95.0, "longitude": -74.08}]},
        {"results": [{"name": "Bogotá", "latitude": -91.0, "longitude": -74.08}]},
        {"results": [{"name": "Bogotá", "latitude": 4.61, "longitude": 181.0}]},
        {"results": [{"name": "Bogotá", "latitude": 4.61, "longitude": -181.0}]},
        {"results": [{"name": "Bogotá", "latitude": "abc", "longitude": -74.08}]},
        {"results": [{"name": "Bogotá", "latitude": True, "longitude": -74.08}]},
        {"results": ["no-es-dict"]},
    ],
)
def test_service_invalid_geocoding_coordinates(bad_geo: dict[str, Any]) -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = make_http_response(200, bad_geo)
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(get_weather_by_city("Bogota"))

    assert exc_info.value.status_code == 502
    assert mock_get.call_count == 1


@pytest.mark.parametrize("temp", [25.4, 0.0, -12.7, -89.2, 56.7])
def test_service_temperature_values(temp: float) -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = [
            make_http_response(200, geo_payload()),
            make_http_response(200, forecast_payload(temperature=temp)),
        ]
        result = asyncio.run(get_weather_by_city("Bogota"))

    assert result.temperature_c == temp


@pytest.mark.parametrize(
    "bad_weather",
    [
        {"daily": {"temperature_2m_max": [20.0], "temperature_2m_min": [10.0]}},
        {"current": {"temperature_2m": 16.5}},
        forecast_payload(temperature=None),
        forecast_payload(temperature="calido"),
        forecast_payload(temperature=True),
        {
            "current": {
                "apparent_temperature": 15.8,
                "relative_humidity_2m": 78,
                "precipitation": 0.0,
                "wind_speed_10m": 7.2,
                "weather_code": 2,
            },
            "daily": {"temperature_2m_max": [19.4], "temperature_2m_min": [9.8]},
        },
        {
            "current": forecast_payload()["current"],
            "daily": {"temperature_2m_max": [], "temperature_2m_min": [9.8]},
        },
    ],
)
def test_service_invalid_forecast_payload(bad_weather: dict[str, Any]) -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = [
            make_http_response(200, geo_payload()),
            make_http_response(200, bad_weather),
        ]
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(get_weather_by_city("Bogota"))

    assert exc_info.value.status_code == 502


@pytest.mark.parametrize("status_code", [400, 429, 500])
def test_service_geocoding_http_errors(status_code: int) -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = make_http_response(status_code, {"error": True})
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(get_weather_by_city("Bogota"))

    assert exc_info.value.status_code == 502


def test_service_malformed_json() -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = make_http_response(200, raw_content=b"{invalid-json")
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(get_weather_by_city("Bogota"))

    assert exc_info.value.status_code == 502


def test_service_connection_error() -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = httpx.ConnectError(
            "secret internal host",
            request=httpx.Request("GET", "https://mock.open-meteo.test"),
        )
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(get_weather_by_city("Bogota"))

    assert exc_info.value.status_code == 503
    assert "secret internal host" not in exc_info.value.detail


def test_service_timeout_error() -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = httpx.ReadTimeout(
            "Timed out",
            request=httpx.Request("GET", "https://mock.open-meteo.test"),
        )
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(get_weather_by_city("Bogota"))

    assert exc_info.value.status_code == 504


def test_service_uses_1_hour_cache_on_repeat_query() -> None:
    full_forecast = {
        "current": forecast_payload()["current"],
        "daily": {
            "time": ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05"],
            "weather_code": [0, 1, 2, 61, 3],
            "temperature_2m_max": [20.0, 21.0, 19.0, 18.0, 20.5],
            "temperature_2m_min": [10.0, 11.0, 9.5, 9.0, 10.2],
            "precipitation_sum": [0.0, 0.0, 0.2, 4.5, 0.0],
        },
    }
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = [
            make_http_response(200, geo_payload()),
            make_http_response(200, full_forecast),
        ]
        first = asyncio.run(get_weather_by_city("Bogota"))
        second = asyncio.run(get_weather_by_city("Bogota"))

    assert mock_get.call_count == 2
    assert len(first.forecast_5days) == 5
    assert first.forecast_5days[3].description == "Lluvia ligera"
    assert second == first

