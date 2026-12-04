from fastapi import APIRouter, Query, status

from backend.app.schemas.weather_schema import (
    ErrorResponse,
    MultiWeatherResponse,
    WeatherResponse,
)
from backend.app.services.weather_service import (
    get_weather_by_city,
    get_weather_for_cities,
)

router = APIRouter(prefix="/api", tags=["weather"])


@router.get(
    "/weather",
    response_model=WeatherResponse,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse, "description": "Nombre de ciudad inválido"},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Ciudad no encontrada"},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse, "description": "Respuesta inválida de Open-Meteo"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse, "description": "Error de conexión con Open-Meteo"},
        status.HTTP_504_GATEWAY_TIMEOUT: {"model": ErrorResponse, "description": "Tiempo de espera agotado"},
    },
)
async def read_weather(
    city: str = Query(..., min_length=1, max_length=100, description="Nombre de la ciudad a consultar"),
) -> WeatherResponse:
    """Consulta la temperatura actual de una ciudad usando Open-Meteo."""
    return await get_weather_by_city(city)


@router.get(
    "/weather/batch",
    response_model=MultiWeatherResponse,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse, "description": "Lista de ciudades inválida"},
    },
)
async def read_weather_batch(
    cities: str = Query(
        ...,
        min_length=2,
        max_length=500,
        description="Nombres de ciudades separados por coma (ej. Bogota,Madrid,Lima)",
    ),
) -> MultiWeatherResponse:
    """Consulta el clima de varias ciudades de forma simultánea."""
    return await get_weather_for_cities(cities)
