import hashlib
import json
import logging
import tempfile
import time
from pathlib import Path
from typing import Any

from fastapi import HTTPException

WMO_WEATHER_CODES: dict[int, str] = {
    0: "Despejado",
    1: "Mayormente despejado",
    2: "Parcialmente nublado",
    3: "Nublado",
    45: "Niebla",
    48: "Niebla con escarcha",
    51: "Llovizna ligera",
    53: "Llovizna moderada",
    55: "Llovizna intensa",
    61: "Lluvia ligera",
    63: "Lluvia moderada",
    65: "Lluvia fuerte",
    71: "Nieve ligera",
    73: "Nieve moderada",
    75: "Nieve intensa",
    80: "Chubascos ligeros",
    81: "Chubascos moderados",
    82: "Chubascos fuertes",
    95: "Tormenta eléctrica",
}

CACHE_DIR = Path(tempfile.gettempdir()) / "weather_app_cache"
CACHE_TTL_SECONDS = 3600  # 1 hora
LOG_FILE = Path(__file__).resolve().parents[3] / "weather_app.log"
ALLOWED_CITY_PUNCTUATION = {" ", "-", "'", "."}


def describe_weather_code(code: int) -> str:
    """Convierte el código WMO de Open-Meteo en una descripción legible."""
    return WMO_WEATHER_CODES.get(code, "Condición meteorológica desconocida")


def validate_city_name(city: str) -> str:
    """Limpia y valida que el nombre de la ciudad sea válido."""
    clean_city = " ".join(city.strip().split())

    if len(clean_city) < 2:
        raise HTTPException(
            status_code=400,
            detail="Ingresa un nombre de ciudad válido (mínimo 2 caracteres).",
        )

    if len(clean_city) > 100:
        raise HTTPException(
            status_code=400,
            detail="El nombre de la ciudad es demasiado largo (máximo 100 caracteres).",
        )

    has_letter = any(ch.isalpha() for ch in clean_city)
    valid_chars = all(ch.isalpha() or ch in ALLOWED_CITY_PUNCTUATION for ch in clean_city)

    if not has_letter or not valid_chars:
        raise HTTPException(
            status_code=400,
            detail="El nombre de la ciudad solo debe contener letras, espacios, guiones o apóstrofes.",
        )

    return clean_city


def _get_cache_path(city: str) -> Path:
    """Genera una ruta segura y multiplataforma para la clave de caché."""
    normalized = " ".join(city.strip().lower().split())
    city_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
    return CACHE_DIR / f"weather_{city_hash}.json"


def read_weather_cache(city: str, ttl_seconds: int = CACHE_TTL_SECONDS) -> dict[str, Any] | None:
    """Lee datos del clima en caché si existen y no han expirado."""
    cache_file = _get_cache_path(city)
    if not cache_file.exists():
        return None

    try:
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        if time.time() - float(cached.get("timestamp", 0)) < ttl_seconds:
            data = cached.get("data")
            if isinstance(data, dict):
                return data
    except (OSError, ValueError, TypeError):
        return None

    return None


def write_weather_cache(city: str, data: dict[str, Any]) -> None:
    """Guarda los datos del clima en caché de forma segura."""
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file = _get_cache_path(city)
        payload = {"timestamp": time.time(), "data": data}
        cache_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except OSError:
        # Si no se puede escribir en caché, no interrumpimos la respuesta al usuario
        pass


def log_weather_response(city: str, data: dict[str, Any], from_cache: bool = False) -> None:
    """Registra la respuesta meteorológica en un archivo de log."""
    logger = logging.getLogger("weather_app")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
        logger.addHandler(handler)

    source = "cache" if from_cache else "api"
    logger.info(
        "city=%s | source=%s | temp=%sC | humidity=%s%% | wind=%skm/h",
        city,
        source,
        data.get("temperature_c"),
        data.get("humidity_percent"),
        data.get("wind_speed_kmh"),
    )
