from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.routes.weather import router as weather_router

BASE_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(
    title="Weather App",
    description="API REST sencilla para consultar el clima actual mediante Open-Meteo.",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=FRONTEND_DIR / "static"), name="static")
app.include_router(weather_router)


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    """Sirve la página principal del frontend."""
    return FileResponse(FRONTEND_DIR / "index.html")
