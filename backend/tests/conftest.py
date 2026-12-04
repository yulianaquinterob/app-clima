import logging
from pathlib import Path

import pytest

from backend.app.utils import weather_helpers


@pytest.fixture(autouse=True)
def isolated_cache_and_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Aísla caché y archivo de log por prueba para mantener resultados reproducibles."""
    monkeypatch.setattr(weather_helpers, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(weather_helpers, "LOG_FILE", tmp_path / "weather_app.log")
    logger = logging.getLogger("weather_app")
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)
