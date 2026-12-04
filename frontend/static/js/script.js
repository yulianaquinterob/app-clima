const form = document.getElementById("weather-form");
const cityInput = document.getElementById("city-input");
const searchButton = document.getElementById("search-button");
const statusMessage = document.getElementById("status-message");
const weatherResults = document.getElementById("weather-results");

const CITY_REGEX = /^[\p{L}\s\-'.]+$/u;
const REQUEST_TIMEOUT_MS = 12000;

function showStatus(text, isError = false) {
  statusMessage.textContent = text;
  statusMessage.classList.remove("hidden", "error");
  if (isError) {
    statusMessage.classList.add("error");
  }
}

function setLoading(isLoading) {
  searchButton.disabled = isLoading;
  searchButton.textContent = isLoading ? "Buscando..." : "Buscar";
}

function validateCity(city) {
  if (!city) {
    return "Debes ingresar el nombre de una ciudad.";
  }
  if (city.length < 2) {
    return "Ingresa un nombre de ciudad válido (mínimo 2 caracteres).";
  }
  if (city.length > 100) {
    return "El nombre de la ciudad es demasiado largo (máximo 100 caracteres).";
  }
  if (!CITY_REGEX.test(city) || !/\p{L}/u.test(city)) {
    return "El nombre de la ciudad solo debe contener letras, espacios, guiones o apóstrofes.";
  }
  return null;
}

function createDetailItem(labelText, valueText) {
  const item = document.createElement("div");
  item.className = "detail-item";

  const label = document.createElement("span");
  label.className = "detail-label";
  label.textContent = labelText;

  const value = document.createElement("span");
  value.className = "detail-value";
  value.textContent = valueText;

  item.append(label, value);
  return item;
}

function getWeatherIcon(code) {
  if (code === 0 || code === 1) return "/static/img/clear.svg";
  if (code === 2) return "/static/img/partly-cloudy.svg";
  if (code === 3 || code === 45 || code === 48) return "/static/img/cloudy.svg";
  if ((code >= 51 && code <= 65) || (code >= 80 && code <= 82)) return "/static/img/rain.svg";
  if (code >= 71 && code <= 75) return "/static/img/snow.svg";
  if (code >= 95) return "/static/img/storm.svg";
  return "/static/img/cloudy.svg";
}

function createWeatherCard(data) {
  const card = document.createElement("div");
  card.className = "result";

  const title = document.createElement("h2");
  title.textContent = data.country ? `${data.city}, ${data.country}` : data.city;

  const icon = document.createElement("img");
  icon.className = "weather-icon";
  icon.src = getWeatherIcon(data.weather_code);
  icon.alt = data.description;

  const temp = document.createElement("p");
  temp.className = "temperature";
  temp.textContent = `${data.temperature_c} °C`;

  const desc = document.createElement("p");
  desc.className = "description";
  desc.textContent = data.description;

  const grid = document.createElement("div");
  grid.className = "details-grid";
  grid.append(
    createDetailItem("Sensación térmica", `${data.apparent_temperature_c} °C`),
    createDetailItem("Humedad", `${data.humidity_percent} %`),
    createDetailItem("Viento", `${data.wind_speed_kmh} km/h`),
    createDetailItem("Precipitación", `${data.precipitation_mm} mm`),
    createDetailItem("Temp. máxima", `${data.temp_max_c} °C`),
    createDetailItem("Temp. mínima", `${data.temp_min_c} °C`)
  );

  card.append(title, icon, temp, desc, grid);

  if (Array.isArray(data.forecast_5days) && data.forecast_5days.length > 0) {
    const forecastSection = document.createElement("div");
    forecastSection.className = "forecast-section";

    const forecastTitle = document.createElement("p");
    forecastTitle.className = "forecast-title";
    forecastTitle.textContent = "Pronóstico de 5 días";

    const forecastList = document.createElement("div");
    forecastList.className = "forecast-list";

    for (const day of data.forecast_5days) {
      const row = document.createElement("div");
      row.className = "forecast-item";

      const dateEl = document.createElement("span");
      dateEl.className = "forecast-date";
      dateEl.textContent = day.date;

      const descEl = document.createElement("span");
      descEl.className = "forecast-desc";
      descEl.textContent = day.description;

      const tempsEl = document.createElement("span");
      tempsEl.className = "forecast-temps";
      tempsEl.textContent = `${day.temp_min_c}° / ${day.temp_max_c}°`;

      row.append(dateEl, descEl, tempsEl);
      forecastList.appendChild(row);
    }

    forecastSection.append(forecastTitle, forecastList);
    card.appendChild(forecastSection);
  }

  return card;
}

function createErrorBanner(city, detail) {
  const banner = document.createElement("p");
  banner.className = "city-error";
  banner.textContent = `${city}: ${detail}`;
  return banner;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const rawCities = cityInput.value
    .split(",")
    .map((item) => item.trim().replace(/\s+/g, " "))
    .filter(Boolean);

  if (rawCities.length === 0) {
    weatherResults.classList.add("hidden");
    showStatus("Debes ingresar el nombre de una ciudad.", true);
    return;
  }

  for (const city of rawCities) {
    const validationError = validateCity(city);
    if (validationError) {
      weatherResults.classList.add("hidden");
      showStatus(`${city}: ${validationError}`, true);
      return;
    }
  }

  weatherResults.replaceChildren();
  weatherResults.classList.add("hidden");
  showStatus(rawCities.length > 1 ? "Consultando varias ciudades..." : "Consultando el clima...");
  setLoading(true);

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  const isBatch = rawCities.length > 1;
  const endpoint = isBatch
    ? `/api/weather/batch?cities=${encodeURIComponent(rawCities.join(","))}`
    : `/api/weather?city=${encodeURIComponent(rawCities[0])}`;

  try {
    const response = await fetch(endpoint, { signal: controller.signal });

    let data = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }

    if (!response.ok) {
      const detail =
        data && typeof data.detail === "string"
          ? data.detail
          : "Ocurrió un error al consultar el clima.";
      throw new Error(detail);
    }

    if (isBatch) {
      for (const item of data.results || []) {
        weatherResults.appendChild(createWeatherCard(item));
      }
      for (const err of data.errors || []) {
        weatherResults.appendChild(createErrorBanner(err.city, err.detail));
      }
    } else {
      weatherResults.appendChild(createWeatherCard(data));
    }

    statusMessage.classList.add("hidden");
    weatherResults.classList.remove("hidden");
  } catch (error) {
    if (error.name === "AbortError") {
      showStatus("La solicitud tardó demasiado. Intenta nuevamente.", true);
    } else if (error instanceof TypeError) {
      showStatus("No se pudo conectar con el servidor. Verifica que esté en ejecución.", true);
    } else {
      showStatus(error.message, true);
    }
  } finally {
    clearTimeout(timeoutId);
    setLoading(false);
  }
});
