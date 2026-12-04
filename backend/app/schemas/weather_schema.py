from pydantic import BaseModel, Field


class ForecastDay(BaseModel):
    date: str = Field(..., description="Fecha del pronóstico (YYYY-MM-DD)")
    weather_code: int = Field(..., description="Código meteorológico WMO")
    description: str = Field(..., description="Descripción del estado del tiempo")
    temp_min_c: float = Field(..., description="Temperatura mínima del día en grados Celsius")
    temp_max_c: float = Field(..., description="Temperatura máxima del día en grados Celsius")
    precipitation_mm: float = Field(..., description="Precipitación acumulada en milímetros")


class WeatherResponse(BaseModel):
    city: str = Field(..., description="Nombre de la ciudad encontrada")
    country: str | None = Field(default=None, description="País de la ciudad")
    temperature_c: float = Field(..., description="Temperatura actual en grados Celsius")
    apparent_temperature_c: float = Field(..., description="Sensación térmica en grados Celsius")
    humidity_percent: int = Field(..., description="Humedad relativa en porcentaje")
    precipitation_mm: float = Field(..., description="Precipitación actual en milímetros")
    wind_speed_kmh: float = Field(..., description="Velocidad del viento en km/h")
    temp_max_c: float = Field(..., description="Temperatura máxima del día en grados Celsius")
    temp_min_c: float = Field(..., description="Temperatura mínima del día en grados Celsius")
    weather_code: int = Field(..., description="Código meteorológico WMO")
    description: str = Field(..., description="Descripción del estado del tiempo")
    forecast_5days: list[ForecastDay] = Field(
        default_factory=list,
        description="Pronóstico diario para los próximos 5 días",
    )


class CityWeatherError(BaseModel):
    city: str = Field(..., description="Ciudad que falló al consultarse")
    detail: str = Field(..., description="Motivo del error")


class MultiWeatherResponse(BaseModel):
    results: list[WeatherResponse] = Field(default_factory=list, description="Clima de las ciudades encontradas")
    errors: list[CityWeatherError] = Field(default_factory=list, description="Errores por ciudad")


class ErrorResponse(BaseModel):
    detail: str = Field(..., description="Mensaje descriptivo del error")
