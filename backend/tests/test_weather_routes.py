from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def make_http_response(status_code: int, json_data: dict) -> httpx.Response:
    return httpx.Response(
        status_code,
        json=json_data,
        request=httpx.Request("GET", "https://mock.open-meteo.test"),
    )


def test_frontend_static_routes() -> None:
    assert client.get("/").status_code == 200
    assert client.get("/static/css/styles.css").status_code == 200
    assert client.get("/static/js/script.js").status_code == 200


def test_weather_route_success_and_consecutive_searches() -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = [
            make_http_response(200, {"results": [{"name": "Bogotá", "country": "Colombia", "latitude": 4.61, "longitude": -74.08}]}),
            make_http_response(
                200,
                {
                    "current": {
                        "temperature_2m": 16.5,
                        "apparent_temperature": 15.8,
                        "relative_humidity_2m": 78,
                        "precipitation": 0.0,
                        "wind_speed_10m": 7.2,
                        "weather_code": 2,
                    },
                    "daily": {"temperature_2m_max": [19.4], "temperature_2m_min": [9.8]},
                },
            ),
            make_http_response(200, {"results": [{"name": "Madrid", "country": "España", "latitude": 40.42, "longitude": -3.70}]}),
            make_http_response(
                200,
                {
                    "current": {
                        "temperature_2m": 14.0,
                        "apparent_temperature": 13.0,
                        "relative_humidity_2m": 55,
                        "precipitation": 0.0,
                        "wind_speed_10m": 5.0,
                        "weather_code": 0,
                    },
                    "daily": {"temperature_2m_max": [18.0], "temperature_2m_min": [7.0]},
                },
            ),
        ]

        r1 = client.get("/api/weather?city=Bogota")
        r2 = client.get("/api/weather?city=Madrid")

    assert r1.status_code == 200
    assert r1.json()["city"] == "Bogotá"
    assert r1.json()["temperature_c"] == 16.5

    assert r2.status_code == 200
    assert r2.json()["city"] == "Madrid"
    assert r2.json()["temperature_c"] == 14.0


def test_weather_route_recovery_after_error() -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = [
            make_http_response(200, {}),
            make_http_response(200, {"results": [{"name": "Lima", "country": "Perú", "latitude": -12.04, "longitude": -77.03}]}),
            make_http_response(
                200,
                {
                    "current": {
                        "temperature_2m": 21.0,
                        "apparent_temperature": 21.0,
                        "relative_humidity_2m": 80,
                        "precipitation": 0.0,
                        "wind_speed_10m": 10.0,
                        "weather_code": 1,
                    },
                    "daily": {"temperature_2m_max": [24.0], "temperature_2m_min": [18.0]},
                },
            ),
        ]

        r_fail = client.get("/api/weather?city=NoExiste")
        r_ok = client.get("/api/weather?city=Lima")

    assert r_fail.status_code == 404
    assert r_ok.status_code == 200
    assert r_ok.json()["city"] == "Lima"


def test_weather_route_missing_or_empty_city() -> None:
    assert client.get("/api/weather").status_code == 422
    assert client.get("/api/weather?city=").status_code == 422
    assert client.get("/api/weather?city=%20%20%20").status_code == 400
    assert client.get(f"/api/weather?city={'A' * 101}").status_code == 422


def test_weather_route_repeated_query_param() -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = [
            make_http_response(200, {"results": [{"name": "Madrid", "country": "España", "latitude": 40.42, "longitude": -3.70}]}),
            make_http_response(
                200,
                {
                    "current": {
                        "temperature_2m": 15.0,
                        "apparent_temperature": 14.5,
                        "relative_humidity_2m": 60,
                        "precipitation": 0.0,
                        "wind_speed_10m": 6.0,
                        "weather_code": 0,
                    },
                    "daily": {"temperature_2m_max": [18.0], "temperature_2m_min": [8.0]},
                },
            ),
        ]
        response = client.get("/api/weather?city=Bogota&city=Madrid")

    assert response.status_code == 200
    assert response.json()["city"] == "Madrid"


def test_weather_route_xss_attempt_rejected() -> None:
    response = client.get("/api/weather?city=<script>alert(1)</script>")
    assert response.status_code == 400
    assert "<script>" not in response.json()["detail"]


def test_weather_route_burst_requests() -> None:
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = [
            make_http_response(200, {"results": [{"name": "Bogotá", "country": "Colombia", "latitude": 4.61, "longitude": -74.08}]}),
            make_http_response(
                200,
                {
                    "current": {
                        "temperature_2m": 16.5,
                        "apparent_temperature": 15.8,
                        "relative_humidity_2m": 78,
                        "precipitation": 0.0,
                        "wind_speed_10m": 7.2,
                        "weather_code": 2,
                    },
                    "daily": {"temperature_2m_max": [19.4], "temperature_2m_min": [9.8]},
                },
            ),
        ] * 10

        statuses = [client.get("/api/weather?city=Bogota").status_code for _ in range(10)]

    assert all(code == 200 for code in statuses)
