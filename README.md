# Weather App

## Resumen del proyecto

**Weather App** es una aplicación web sencilla desarrollada con **Python**, **FastAPI**, **HTML**, **CSS** y **JavaScript**. Permite a los usuarios ingresar el nombre de una ciudad para consultar su clima actual en grados Celsius utilizando las APIs públicas de **Open-Meteo** (Geocoding API y Forecast API), con validación de entradas tanto en el frontend como en el backend y manejo diferenciado de errores.

## Lista de funcionalidades

- **Búsqueda de una o varias ciudades:** Convierte el nombre de cada ciudad a coordenadas geográficas mediante la Geocoding API de Open-Meteo y consulta en paralelo el pronóstico en `GET /api/weather` y `GET /api/weather/batch`.
- **Datos meteorológicos completos:** Muestra temperatura actual (`°C`), sensación térmica (`°C`), humedad relativa (`%`), velocidad del viento (`km/h`), precipitación (`mm`), temperatura máxima (`°C`), temperatura mínima (`°C`), descripción en español e íconos SVG dinámicos.
- **Pronóstico de 5 días:** Incluye el pronóstico diario para los próximos 5 días en la misma consulta a Open-Meteo.
- **Caché multiplataforma de 1 hora:** Almacena respuestas recientes en disco (`tempfile.gettempdir()`) para evitar llamadas repetidas a Open-Meteo.
- **Registro en archivo (`weather_app.log`):** Guarda un historial de consultas y respuestas obtenidas desde la API o caché.
- **Validación de entradas y rango geográfico:** Verifica en frontend y backend que el nombre de la ciudad sea válido (incluyendo letras Unicode) y valida que las coordenadas estén en rango geográfico.
- **Manejo de errores:** Diferencia entre entradas inválidas (`400`/`422`), ciudades no encontradas (`404`), respuestas inválidas de Open-Meteo (`502`), errores de conexión (`503`) y tiempos de espera agotados (`504`).
- **Interfaz web amigable y adaptable:** Permite realizar búsquedas consecutivas sin recargar la página, muestra estado de carga y se adapta a escritorio y móvil.
- **Documentación interactiva de API:** Disponible automáticamente con Swagger UI en `/docs`.

## Estructura del proyecto

```text
aplicacion-clima/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── routes/
│   │   │   └── weather.py
│   │   ├── services/
│   │   │   └── weather_service.py
│   │   ├── schemas/
│   │   │   └── weather_schema.py
│   │   └── utils/
│   │       └── weather_helpers.py
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_weather_helpers.py
│   │   ├── test_weather_routes.py
│   │   ├── test_weather_schema.py
│   │   └── test_weather_service.py
│   └── requirements.txt
│
├── frontend/
│   ├── index.html
│   └── static/
│       ├── css/
│       │   └── styles.css
│       ├── js/
│       │   └── script.js
│       └── img/
│
├── .gitignore
└── README.md
```

## Instrucciones de instalación

### Requisitos previos
- Python 3.10 o superior.
- Conexión a internet para consultar Open-Meteo.

### Pasos de instalación

1. **Crear el entorno virtual** (en la raíz del proyecto):
   ```powershell
   python -m venv .venv
   ```

2. **Activar el entorno virtual:**
   - En Windows (PowerShell):
     ```powershell
     .\.venv\Scripts\Activate.ps1
     ```
   - En macOS / Linux:
     ```bash
     source .venv/bin/activate
     ```

3. **Instalar las dependencias:**
   ```powershell
   pip install -r backend/requirements.txt
   ```

## Guía de uso

1. **Iniciar el servidor** desde la raíz del proyecto con el entorno virtual activado:
   ```powershell
   uvicorn backend.app.main:app --reload
   ```
2. **Abrir la aplicación en el navegador:**
   - Interfaz web: `http://127.0.0.1:8000`
   - Documentación de la API (Swagger UI): `http://127.0.0.1:8000/docs`
3. **Consultar una ciudad:** Escribe el nombre de una ciudad (por ejemplo, `Bogotá`, `Madrid` o `Ciudad de México`) y presiona **Buscar**. Puedes realizar nuevas búsquedas sin recargar la página.

### Endpoints disponibles

- `GET /`: Sirve la interfaz web (`frontend/index.html`).
- `GET /api/weather?city=<nombre>`: Devuelve el clima actual de la ciudad en formato JSON.

## Ejemplo de resultados

### Consulta exitosa (`GET /api/weather?city=Bogota`)
```json
{
  "city": "Bogotá",
  "country": "Colombia",
  "temperature_c": 16.5,
  "apparent_temperature_c": 15.8,
  "humidity_percent": 78,
  "precipitation_mm": 0.0,
  "wind_speed_kmh": 7.2,
  "temp_max_c": 19.4,
  "temp_min_c": 9.8,
  "weather_code": 2,
  "description": "Parcialmente nublado"
}
```

### Ciudad no encontrada (`404 Not Found`)
```json
{
  "detail": "No se encontró la ciudad 'CiudadInventadaXYZ'."
}
```

### Entrada inválida (`400 Bad Request`)
```json
{
  "detail": "El nombre de la ciudad solo debe contener letras, espacios, guiones o apóstrofes."
}
```

## Mejoras futuras

- **Pronóstico por horas:** Añadir gráficas o tarjetas de evolución horaria para el día actual.
- **Selector de unidades:** Permitir alternar entre grados Celsius (`°C`) y Fahrenheit (`°F`).
- **Rotación automática de logs:** Configurar `RotatingFileHandler` para limitar el tamaño máximo de `weather_app.log`.
