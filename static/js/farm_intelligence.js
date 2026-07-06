const farmIntelligenceForm = document.getElementById("farmIntelligenceForm");
const generateSensorDataBtn = document.getElementById("generateSensorDataBtn");
const autoRefreshSensors = document.getElementById("autoRefreshSensors");
const liveSensorBadge = document.getElementById("liveSensorBadge");
const liveSensorMode = document.getElementById("liveSensorMode");
const alertsContainer = document.getElementById("farmintelAlerts");
const trendCanvas = document.getElementById("farmTrendChart");

const fieldIds = [
    "crop_name",
    "season",
    "soil_type",
    "location",
    "ph",
    "nitrogen",
    "phosphorus",
    "potassium",
    "moisture",
    "temperature",
    "humidity",
    "weather_forecast",
    "disease_status",
    "last_updated"
];

const numericSensorFields = {
    moisture: { min: 0, max: 100 },
    temperature: { min: -10, max: 55 },
    humidity: { min: 0, max: 100 },
    ph: { min: 0, max: 14 },
    nitrogen: { min: 0, max: 100 },
    phosphorus: { min: 0, max: 100 },
    potassium: { min: 0, max: 100 }
};

const trendHistory = {
    labels: [],
    moisture: [],
    temperature: []
};

let farmTrendChart = null;
let lastTrendSignature = null;

function setFieldValue(id, value) {
    const element = document.getElementById(id);
    if (!element || value === undefined || value === null) return;
    element.value = value;
}

function setText(id, value) {
    const element = document.getElementById(id);
    if (element && value !== undefined && value !== null) {
        element.textContent = value;
    }
}

function clamp(value, min, max) {
    return Math.min(max, Math.max(min, value));
}

function getNumericValue(id, fallback = 0) {
    const element = document.getElementById(id);
    const value = Number.parseFloat(element?.value ?? "");
    return Number.isFinite(value) ? value : fallback;
}

function setNumericValue(id, value) {
    const rules = numericSensorFields[id];
    const nextValue = rules ? clamp(value, rules.min, rules.max) : value;
    setFieldValue(id, nextValue.toFixed(1));
}

function formatTimestamp(date = new Date()) {
    return new Intl.DateTimeFormat("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: true
    }).format(date);
}

function updateTimestamp(reasonText) {
    const timestamp = formatTimestamp();
    setFieldValue("last_updated", timestamp);
    setText("sensorTimestamp", timestamp);
    setText("sensorState", reasonText);
}

function updateLiveStatus(autoMode) {
    if (autoMode) {
        if (liveSensorBadge) {
            liveSensorBadge.innerHTML = '<i class="fa-solid fa-circle"></i> Live Sensor Stream Active';
        }
        if (liveSensorMode) {
            liveSensorMode.innerHTML = '<i class="fa-solid fa-microchip"></i> Virtual IoT Feed Running';
        }
        setText("sensorState", "Auto-refreshing field sensors every 7 seconds");
    } else {
        if (liveSensorBadge) {
            liveSensorBadge.innerHTML = '<i class="fa-solid fa-circle"></i> Live Sensor Stream Ready';
        }
        if (liveSensorMode) {
            liveSensorMode.innerHTML = '<i class="fa-solid fa-microchip"></i> Manual sensor control active';
        }
        setText("sensorState", "Auto refresh paused. Generate or edit sensor values manually.");
    }
}

function buildAlertMarkup(level, title, message) {
    return `
        <article class="farmintel-alert-item ${level}">
            <strong>${title}</strong>
            <p>${message}</p>
        </article>
    `;
}

function updateAlerts() {
    if (!alertsContainer) return;

    const moisture = getNumericValue("moisture", 50);
    const temperature = getNumericValue("temperature", 25);
    const humidity = getNumericValue("humidity", 60);
    const weatherForecast = document.getElementById("weather_forecast")?.value || "No Rain";
    const alerts = [];

    if (moisture < 30) {
        alerts.push(buildAlertMarkup(
            "high",
            "Irrigation Alert",
            "Root-zone moisture is critically low. Start irrigation planning immediately."
        ));
    } else if (moisture < 42) {
        alerts.push(buildAlertMarkup(
            "medium",
            "Moisture Watch",
            "Moisture is trending down. Recheck irrigation timing soon."
        ));
    }

    if (humidity > 82) {
        alerts.push(buildAlertMarkup(
            "high",
            "Fungal Risk Alert",
            "Ambient humidity is very high, which can increase disease pressure."
        ));
    } else if (humidity > 72) {
        alerts.push(buildAlertMarkup(
            "medium",
            "Humidity Watch",
            "Humidity is elevated. Keep crop canopy and disease conditions under observation."
        ));
    }

    if (temperature > 36) {
        alerts.push(buildAlertMarkup(
            "high",
            "Heat Stress Warning",
            "Field temperature is high enough to stress the crop and accelerate moisture loss."
        ));
    } else if (temperature > 32) {
        alerts.push(buildAlertMarkup(
            "medium",
            "Temperature Watch",
            "Field climate is warming. Watch evapotranspiration and crop stress signals."
        ));
    }

    if (weatherForecast === "Rain" && moisture > 75) {
        alerts.push(buildAlertMarkup(
            "medium",
            "Drainage Watch",
            "Rain is expected while soil is already wet. Avoid extra irrigation and inspect runoff paths."
        ));
    }

    if (!alerts.length) {
        alerts.push(buildAlertMarkup(
            "low",
            "System Stable",
            "Sensor readings are within a workable operating range for routine monitoring."
        ));
    }

    alertsContainer.innerHTML = alerts.join("");
}

function initTrendChart() {
    if (!trendCanvas || typeof Chart === "undefined") return;

    farmTrendChart = new Chart(trendCanvas, {
        type: "line",
        data: {
            labels: trendHistory.labels,
            datasets: [
                {
                    label: "Soil Moisture",
                    data: trendHistory.moisture,
                    borderColor: "#16a34a",
                    backgroundColor: "rgba(22, 163, 74, 0.14)",
                    borderWidth: 2,
                    tension: 0.35,
                    fill: true,
                    pointRadius: 2,
                    pointHoverRadius: 3
                },
                {
                    label: "Temperature",
                    data: trendHistory.temperature,
                    borderColor: "#ea580c",
                    backgroundColor: "rgba(234, 88, 12, 0.08)",
                    borderWidth: 2,
                    tension: 0.35,
                    fill: false,
                    pointRadius: 2,
                    pointHoverRadius: 3
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: "top",
                    labels: {
                        boxWidth: 10,
                        usePointStyle: true
                    }
                }
            },
            scales: {
                x: {
                    grid: {
                        display: false
                    }
                },
                y: {
                    grid: {
                        color: "rgba(207, 221, 217, 0.7)"
                    },
                    ticks: {
                        maxTicksLimit: 5
                    }
                }
            }
        }
    });
}

function updateTrendChart() {
    if (!farmTrendChart) return;
    farmTrendChart.update("none");
}

function pushTrendPoint() {
    const moisture = getNumericValue("moisture", 50);
    const temperature = getNumericValue("temperature", 25);
    const timestamp = document.getElementById("last_updated")?.value || formatTimestamp();
    const shortLabel = timestamp.split(", ").pop()?.slice(0, 8) || timestamp.slice(-8);
    const signature = `${shortLabel}-${moisture.toFixed(1)}-${temperature.toFixed(1)}`;

    if (signature === lastTrendSignature) {
        return;
    }

    lastTrendSignature = signature;
    trendHistory.labels.push(shortLabel);
    trendHistory.moisture.push(Number(moisture.toFixed(1)));
    trendHistory.temperature.push(Number(temperature.toFixed(1)));

    while (trendHistory.labels.length > 8) {
        trendHistory.labels.shift();
        trendHistory.moisture.shift();
        trendHistory.temperature.shift();
    }

    updateTrendChart();
}

function syncSnapshot() {
    const moisture = document.getElementById("moisture")?.value || "--";
    const temperature = document.getElementById("temperature")?.value || "--";
    const humidity = document.getElementById("humidity")?.value || "--";
    const timestamp = document.getElementById("last_updated")?.value || "Waiting for sensor sync";

    setText("moistureSignal", `${moisture}%`);
    setText("temperatureSignal", `${temperature}°C`);
    setText("humiditySignal", `${humidity}%`);
    setText("sensorTimestamp", timestamp);
    updateAlerts();
    pushTrendPoint();
}

function applyLocalSensorDrift() {
    const weatherForecast = document.getElementById("weather_forecast")?.value || "No Rain";

    let moisture = getNumericValue("moisture", 50);
    let temperature = getNumericValue("temperature", 25);
    let humidity = getNumericValue("humidity", 60);
    let ph = getNumericValue("ph", 7);
    let nitrogen = getNumericValue("nitrogen", 25);
    let phosphorus = getNumericValue("phosphorus", 15);
    let potassium = getNumericValue("potassium", 20);

    const temperatureDrift = (Math.random() - 0.5) * 0.8;
    const humidityDrift = (Math.random() - 0.5) * 1.8 - (temperature > 34 ? 0.2 : 0);
    const moistureBias = weatherForecast === "Rain" ? 0.25 : -0.2;
    const moistureDrift = moistureBias + (Math.random() - 0.5) * 1.0 - (temperature > 34 ? 0.15 : 0);

    temperature += temperatureDrift;
    humidity += humidityDrift - (temperatureDrift > 0 ? 0.15 : -0.05);
    moisture += moistureDrift;

    if (Math.random() < 0.18) {
        ph += (Math.random() - 0.5) * 0.1;
    }
    if (Math.random() < 0.15) {
        nitrogen += (Math.random() - 0.5) * 0.4;
    }
    if (Math.random() < 0.12) {
        phosphorus += (Math.random() - 0.5) * 0.3;
    }
    if (Math.random() < 0.12) {
        potassium += (Math.random() - 0.5) * 0.3;
    }

    setNumericValue("moisture", moisture);
    setNumericValue("temperature", temperature);
    setNumericValue("humidity", humidity);
    setNumericValue("ph", ph);
    setNumericValue("nitrogen", nitrogen);
    setNumericValue("phosphorus", phosphorus);
    setNumericValue("potassium", potassium);

    updateTimestamp("Virtual IoT feed refreshed with live sensor drift");
    syncSnapshot();
}

async function loadSensorData() {
    const params = new URLSearchParams({
        crop_name: document.getElementById("crop_name")?.value || "",
        season: document.getElementById("season")?.value || "",
        soil_type: document.getElementById("soil_type")?.value || "",
        location: document.getElementById("location")?.value || "",
        disease_status: document.getElementById("disease_status")?.value || "healthy"
    });

    if (generateSensorDataBtn) {
        generateSensorDataBtn.disabled = true;
        generateSensorDataBtn.classList.add("loading");
    }

    try {
        const response = await fetch(`/farm-intelligence/sensor-data?${params.toString()}`);
        if (!response.ok) {
            throw new Error("Unable to load sensor data");
        }

        const data = await response.json();
        fieldIds.forEach((id) => setFieldValue(id, data[id]));
        setText("sensorState", "Virtual IoT feed refreshed from farm simulation engine");
        syncSnapshot();
    } catch (error) {
        setText("sensorState", "Sensor refresh failed. Retry generation.");
    } finally {
        if (generateSensorDataBtn) {
            generateSensorDataBtn.disabled = false;
            generateSensorDataBtn.classList.remove("loading");
        }
    }
}

let sensorRefreshTimer = null;

function setAutoRefresh(enabled) {
    if (sensorRefreshTimer) {
        clearInterval(sensorRefreshTimer);
        sensorRefreshTimer = null;
    }

    updateLiveStatus(enabled);

    if (enabled) {
        sensorRefreshTimer = setInterval(applyLocalSensorDrift, 7000);
    }
}

if (generateSensorDataBtn) {
    generateSensorDataBtn.addEventListener("click", loadSensorData);
}

if (autoRefreshSensors) {
    autoRefreshSensors.addEventListener("change", () => {
        setAutoRefresh(autoRefreshSensors.checked);
    });
}

fieldIds.forEach((id) => {
    const element = document.getElementById(id);
    if (element) {
        element.addEventListener("input", syncSnapshot);
        element.addEventListener("change", syncSnapshot);
    }
});

if (farmIntelligenceForm) {
    farmIntelligenceForm.addEventListener("submit", () => {
        const submitButton = farmIntelligenceForm.querySelector(".farmintel-submit-btn");
        if (!submitButton) return;
        submitButton.disabled = true;
        submitButton.classList.add("loading");
        const label = submitButton.querySelector("span");
        if (label) {
            label.textContent = "Running Smart Farm Decision Engine...";
        }
    });
}

window.addEventListener("pageshow", () => {
    const submitButton = document.querySelector(".farmintel-submit-btn");
    if (!submitButton) return;
    submitButton.disabled = false;
    submitButton.classList.remove("loading");
    const label = submitButton.querySelector("span");
    if (label) {
        label.textContent = "Run Smart Farm Decision Engine";
    }
});

initTrendChart();
updateLiveStatus(false);
syncSnapshot();
