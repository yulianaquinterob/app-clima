import asyncio
from typing import Any

import httpx
from fastapi import HTTPException, status

from backend.app.schemas.weather_schema import (
    CityWeatherError,
    ForecastDay,
    MultiWeatherResponse,
    WeatherResponse,
)
from backend.app.utils.weather_helpers import (
    describe_weather_code,
    log_weather_response,
    read_weather_cache,
    validate_city_name,
    write_weather_cache,
)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
REQUEST_TIMEOUT_SECONDS = 10.0
MAX_CITIES_PER_BATCH = 10
FORECAST_DAYS = 5

CURRENT_FIELDS = (
    "temperature_2m,apparent_temperature,relative_humidity_2m,"
    "precipitation,wind_speed_10m,weather_code"
)
DAILY_FIELDS = "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum"


def _to_float(value: Any, error_detail: str) -> float:
    """Convierte un valor a float rechazando booleanos y tipos inválidos."""
    if isinstance(value, bool):
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=error_detail)
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=error_detail) from exc


def _to_int(value: Any, error_detail: str) -> int:
    """Convierte un valor a int rechazando booleanos y tipos inválidos."""
    if isinstance(value, bool):
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=error_detail)
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=error_detail) from exc


def _validate_coordinates(raw_lat: Any, raw_lon: Any) -> tuple[float, float]:
    """Valida que la latitud y longitud sean numéricas y estén en rango geográfico."""
    lat = _to_float(raw_lat, "Open-Meteo devolvió coordenadas inválidas.")
    lon = _to_float(raw_lon, "Open-Meteo devolvió coordenadas inválidas.")
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Open-Meteo devolvió coordenadas fuera del rango geográfico válido.",
        )
    return lat, lon


async def _fetch_json(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    """Ejecuta una petición GET y valida errores de red, timeout y formato JSON."""
    try:
        response = await client.get(url, params=params)
        response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="El servicio de Open-Meteo tardó demasiado en responder.",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo conectar con el servicio de Open-Meteo.",
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="El servicio de Open-Meteo devolvió una respuesta de error.",
        ) from exc

    try:
        data = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Open-Meteo devolvió una respuesta con formato inválido.",
        ) from exc

    if not isinstance(data, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Open-Meteo devolvió una estructura de datos inesperada.",
        )

    return data


def _extract_first_float(daily: dict[str, Any], key: str) -> float:
    """Extrae el primer valor numérico de una lista diaria de Open-Meteo."""
    values = daily.get(key)
    if not isinstance(values, list) or not values:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Open-Meteo devolvió datos diarios incompletos.",
        )
    return _to_float(values[0], "Open-Meteo devolvió valores diarios inválidos.")


def _build_5day_forecast(daily: dict[str, Any]) -> list[ForecastDay]:
    """Construye la lista de pronóstico de hasta 5 días a partir de los datos diarios."""
    dates = daily.get("time")
    codes = daily.get("weather_code")
    max_temps = daily.get("temperature_2m_max")
    min_temps = daily.get("temperature_2m_min")
    precip = daily.get("precipitation_sum")

    if not all(isinstance(seq, list) for seq in (dates, codes, max_temps, min_temps, precip)):
        return []

    forecast: list[ForecastDay] = []
    for date, code, t_max, t_min, rain in zip(dates, codes, max_temps, min_temps, precip):
        try:
            wmo_code = _to_int(code, "Código meteorológico inválido.")
            forecast.append(
                ForecastDay(
                    date=str(date),
                    weather_code=wmo_code,
                    description=describe_weather_code(wmo_code),
                    temp_min_c=_to_float(t_min, "Temperatura mínima inválida."),
                    temp_max_c=_to_float(t_max, "Temperatura máxima inválida."),
                    precipitation_mm=_to_float(rain, "Precipitación inválida."),
                )
            )
        except HTTPException:
            continue
    return forecast


async def _get_weather_with_client(client: httpx.AsyncClient, city: str) -> WeatherResponse:
    """Consulta una ciudad usando caché de 1 hora o reutilizando el cliente HTTP."""
    clean_city = validate_city_name(city)

    cached = read_weather_cache(clean_city)
    if cached is not None:
        log_weather_response(clean_city, cached, from_cache=True)
        return WeatherResponse(**cached)

    geo_data = await _fetch_json(
        client,
        GEOCODING_URL,
        {"name": clean_city, "count": 1, "language": "es", "format": "json"},
    )

    results = geo_data.get("results")
    if not isinstance(results, list) or not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró la ciudad '{clean_city}'.",
        )

    location = results[0]
    if not isinstance(location, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="La respuesta de geolocalización de Open-Meteo es inválida.",
        )

    location_name = location.get("name")
    if not isinstance(location_name, str):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Open-Meteo devolvió datos de ciudad incompletos.",
        )

    latitude, longitude = _validate_coordinates(location.get("latitude"), location.get("longitude"))

    weather_data = await _fetch_json(
        client,
        FORECAST_URL,
        {
            "latitude": latitude,
            "longitude": longitude,
            "current": CURRENT_FIELDS,
            "daily": DAILY_FIELDS,
            "timezone": "auto",
            "forecast_days": FORECAST_DAYS,
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
        },
    )

    current = weather_data.get("current")
    daily = weather_data.get("daily")
    if not isinstance(current, dict) or not isinstance(daily, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Open-Meteo devolvió datos meteorológicos inesperados.",
        )

    err_msg = "Open-Meteo devolvió valores meteorológicos inválidos."
    temperature_c = _to_float(current.get("temperature_2m"), err_msg)
    apparent_temperature_c = _to_float(current.get("apparent_temperature"), err_msg)
    humidity_percent = _to_int(current.get("relative_humidity_2m"), err_msg)
    precipitation_mm = _to_float(current.get("precipitation"), err_msg)
    wind_speed_kmh = _to_float(current.get("wind_speed_10m"), err_msg)
    weather_code = _to_int(current.get("weather_code", -1), err_msg)

    temp_max_c = _extract_first_float(daily, "temperature_2m_max")
    temp_min_c = _extract_first_float(daily, "temperature_2m_min")
    forecast_5days = _build_5day_forecast(daily)
    country = location.get("country")

    result = WeatherResponse(
        city=location_name,
        country=country if isinstance(country, str) else None,
        temperature_c=temperature_c,
        apparent_temperature_c=apparent_temperature_c,
        humidity_percent=humidity_percent,
        precipitation_mm=precipitation_mm,
        wind_speed_kmh=wind_speed_kmh,
        temp_max_c=temp_max_c,
        temp_min_c=temp_min_c,
        weather_code=weather_code,
        description=describe_weather_code(weather_code),
        forecast_5days=forecast_5days,
    )
    payload = result.model_dump()
    write_weather_cache(clean_city, payload)
    log_weather_response(clean_city, payload, from_cache=False)
    return result


async def get_weather_by_city(city: str) -> WeatherResponse:
    """Busca las coordenadas de la ciudad y consulta su clima actual y pronóstico en Open-Meteo."""
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        return await _get_weather_with_client(client, city)


async def get_weather_for_cities(cities_raw: str) -> MultiWeatherResponse:
    """Consulta el clima de múltiples ciudades en paralelo reutilizando conexiones."""
    raw_items = [item.strip() for item in cities_raw.split(",") if item.strip()]
    if not raw_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debes ingresar al menos una ciudad.",
        )

    unique_cities: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        normalized = " ".join(item.split()).lower()
        if normalized not in seen:
            seen.add(normalized)
            unique_cities.append(item)

    if len(unique_cities) > MAX_CITIES_PER_BATCH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Puedes consultar un máximo de {MAX_CITIES_PER_BATCH} ciudades a la vez.",
        )

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        responses = await asyncio.gather(
            *(_get_weather_with_client(client, city) for city in unique_cities),
            return_exceptions=True,
        )

    results: list[WeatherResponse] = []
    errors: list[CityWeatherError] = []

    for city, outcome in zip(unique_cities, responses):
        if isinstance(outcome, WeatherResponse):
            results.append(outcome)
        elif isinstance(outcome, HTTPException):
            errors.append(CityWeatherError(city=city, detail=str(outcome.detail)))
        else:
            errors.append(CityWeatherError(city=city, detail="Error inesperado al consultar la ciudad."))

    return MultiWeatherResponse(results=results, errors=errors)
