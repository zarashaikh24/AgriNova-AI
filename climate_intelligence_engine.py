from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests


class ClimateIntelligenceError(Exception):
    """Raised when live climate data could not be fetched or interpreted."""


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

SOIL_WATER_HOLDING = {
    "sandy": 0.65,
    "sandy loam": 0.78,
    "loam": 1.0,
    "silty loam": 1.05,
    "clay": 1.12,
    "black": 1.08,
    "red": 0.82,
}

STAGE_FACTORS = {
    "seedling": {"water_need": 1.2, "heat_sensitivity": 1.2, "wind_sensitivity": 1.1},
    "growing": {"water_need": 1.0, "heat_sensitivity": 1.0, "wind_sensitivity": 1.0},
    "harvesting": {"water_need": 0.72, "heat_sensitivity": 0.9, "wind_sensitivity": 1.25},
}

CROP_PROFILES = {
    "rice": {"heatwave_temp": 37, "humidity_disease": 88, "heavy_rain_mm": 45, "crop_family": "rice"},
    "wheat": {"heatwave_temp": 34, "humidity_disease": 80, "heavy_rain_mm": 30, "crop_family": "wheat"},
    "maize": {"heatwave_temp": 36, "humidity_disease": 85, "heavy_rain_mm": 35, "crop_family": "cereal"},
    "corn": {"heatwave_temp": 36, "humidity_disease": 85, "heavy_rain_mm": 35, "crop_family": "cereal"},
    "cotton": {"heatwave_temp": 38, "humidity_disease": 82, "heavy_rain_mm": 28, "crop_family": "fiber"},
    "tomato": {"heatwave_temp": 35, "humidity_disease": 84, "heavy_rain_mm": 25, "crop_family": "vegetable"},
    "potato": {"heatwave_temp": 32, "humidity_disease": 85, "heavy_rain_mm": 25, "crop_family": "vegetable"},
    "onion": {"heatwave_temp": 34, "humidity_disease": 82, "heavy_rain_mm": 22, "crop_family": "vegetable"},
    "chilli": {"heatwave_temp": 35, "humidity_disease": 82, "heavy_rain_mm": 25, "crop_family": "vegetable"},
    "okra": {"heatwave_temp": 36, "humidity_disease": 83, "heavy_rain_mm": 24, "crop_family": "vegetable"},
    "sugarcane": {"heatwave_temp": 39, "humidity_disease": 88, "heavy_rain_mm": 40, "crop_family": "cash"},
}

WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Light rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Light snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    80: "Rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Severe thunderstorm",
}


@dataclass
class ClimateInput:
    location: str
    crop_name: str
    crop_stage: str
    soil_type: str
    soil_moisture: Optional[float] = None


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _title_case_location(value: str) -> str:
    words = [word for word in str(value or "").strip().split() if word]
    return " ".join(word[:1].upper() + word[1:] for word in words)


def _crop_key(crop_name: str) -> str:
    return (crop_name or "").strip().lower()


def _crop_profile(crop_name: str) -> Dict[str, Any]:
    key = _crop_key(crop_name)
    return CROP_PROFILES.get(key, {"heatwave_temp": 36, "humidity_disease": 85, "heavy_rain_mm": 32, "crop_family": "general"})


def _stage_profile(crop_stage: str) -> Dict[str, float]:
    key = (crop_stage or "").strip().lower()
    return STAGE_FACTORS.get(key, STAGE_FACTORS["growing"])


def _soil_factor(soil_type: str) -> float:
    key = (soil_type or "").strip().lower()
    return SOIL_WATER_HOLDING.get(key, 0.9)


def _hours_until(values: List[float], threshold: float, comparator: str = ">=") -> Optional[int]:
    for index, value in enumerate(values):
        if comparator == ">=" and value >= threshold:
            return index + 1
        if comparator == "<=" and value <= threshold:
            return index + 1
    return None


def _time_phrase(hours: Optional[int] = None, days: Optional[int] = None) -> str:
    if hours is not None:
        if hours <= 12:
            return "within next 12 hours"
        if hours <= 24:
            return "within next 24 hours"
        return f"within next {hours} hours"
    if days is not None:
        if days <= 1:
            return "within next 24 hours"
        return f"in next {days} days"
    return "soon"


def _max_abs_change(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    return max(abs(values[index] - values[index - 1]) for index in range(1, len(values)))


def geocode_location(location: str) -> Dict[str, Any]:
    try:
        response = requests.get(
            GEOCODING_URL,
            params={"name": location, "count": 1, "language": "en", "format": "json"},
            timeout=12,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise ClimateIntelligenceError("Unable to reach the live location service right now. Please try again shortly.") from exc

    results = payload.get("results") or []
    if not results:
        raise ClimateIntelligenceError("Location not found. Please enter a valid city or village name.")

    result = results[0]
    return {
        "name": result.get("name", location),
        "latitude": result["latitude"],
        "longitude": result["longitude"],
        "country": result.get("country", ""),
        "admin1": result.get("admin1", ""),
        "timezone": result.get("timezone", "auto"),
    }


def fetch_live_climate(location: str, forecast_days: int = 7) -> Dict[str, Any]:
    place = geocode_location(location)

    try:
        response = requests.get(
            FORECAST_URL,
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "forecast_days": forecast_days,
                "timezone": "auto",
                "current": [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "precipitation",
                    "wind_speed_10m",
                    "weather_code",
                ],
                "hourly": [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "precipitation",
                    "precipitation_probability",
                    "wind_speed_10m",
                ],
                "daily": [
                    "weather_code",
                    "temperature_2m_max",
                    "temperature_2m_min",
                    "precipitation_sum",
                    "precipitation_probability_max",
                    "relative_humidity_2m_mean",
                    "wind_speed_10m_max",
                ],
            },
            timeout=14,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise ClimateIntelligenceError("Live weather data is temporarily unavailable. Please retry in a few moments.") from exc

    current = payload.get("current") or {}
    daily = payload.get("daily") or {}
    hourly = payload.get("hourly") or {}

    if not current or not daily or not hourly:
        raise ClimateIntelligenceError("Live climate data is temporarily unavailable for this location.")

    forecast = []
    daily_times = daily.get("time", [])
    for index, forecast_date in enumerate(daily_times):
        forecast.append(
            {
                "date": forecast_date,
                "label": datetime.fromisoformat(forecast_date).strftime("%a"),
                "condition": WEATHER_CODES.get((daily.get("weather_code") or [0])[index], "Forecast update"),
                "temperature_max": round(_safe_float((daily.get("temperature_2m_max") or [0])[index]), 1),
                "temperature_min": round(_safe_float((daily.get("temperature_2m_min") or [0])[index]), 1),
                "rainfall_mm": round(_safe_float((daily.get("precipitation_sum") or [0])[index]), 1),
                "rainfall_probability": round(_safe_float((daily.get("precipitation_probability_max") or [0])[index]), 1),
                "humidity": round(_safe_float((daily.get("relative_humidity_2m_mean") or [0])[index]), 1),
                "wind_speed": round(_safe_float((daily.get("wind_speed_10m_max") or [0])[index]), 1),
            }
        )

    hourly_probabilities = [_safe_float(value) for value in (hourly.get("precipitation_probability") or [])]
    hourly_rain = [_safe_float(value) for value in (hourly.get("precipitation") or [])]
    hourly_temperature = [_safe_float(value) for value in (hourly.get("temperature_2m") or [])]
    hourly_humidity = [_safe_float(value) for value in (hourly.get("relative_humidity_2m") or [])]
    hourly_wind = [_safe_float(value) for value in (hourly.get("wind_speed_10m") or [])]
    hourly_times = hourly.get("time") or []

    next_24h_probability = round(max(hourly_probabilities[:24] or [0]), 1)
    location_label = ", ".join(
        filter(
            None,
            [
                _title_case_location(place["name"]),
                _title_case_location(place["admin1"]),
                place["country"],
            ],
        )
    )

    return {
        "location_label": location_label,
        "coordinates": {"lat": place["latitude"], "lon": place["longitude"]},
        "timezone": payload.get("timezone", place["timezone"]),
        "current": {
            "temperature": round(_safe_float(current.get("temperature_2m")), 1),
            "humidity": round(_safe_float(current.get("relative_humidity_2m")), 1),
            "rainfall_mm": round(_safe_float(current.get("precipitation")), 1),
            "rainfall_probability": next_24h_probability,
            "wind_speed": round(_safe_float(current.get("wind_speed_10m")), 1),
            "condition": WEATHER_CODES.get(current.get("weather_code", 0), "Live forecast"),
        },
        "forecast": forecast,
        "hourly": {
            "time": hourly_times,
            "precipitation_probability": hourly_probabilities,
            "precipitation": hourly_rain,
            "temperature": hourly_temperature,
            "humidity": hourly_humidity,
            "wind_speed": hourly_wind,
        },
    }


def build_rainfall_intelligence(
    crop_name: str,
    crop_stage: str,
    current: Dict[str, Any],
    forecast: List[Dict[str, Any]],
    hourly: Dict[str, Any],
) -> Dict[str, Any]:
    crop_profile = _crop_profile(crop_name)
    crop_key = _crop_key(crop_name)
    rain_hours = _hours_until(hourly.get("precipitation_probability", [])[:72], 65, ">=")
    heavy_rain_hours = _hours_until(hourly.get("precipitation_probability", [])[:72], 85, ">=")
    next_3_day_rain = sum(day["rainfall_mm"] for day in forecast[:3])
    next_3_day_prob = max([day["rainfall_probability"] for day in forecast[:3]] or [0])
    next_3_day_humidity = max([day["humidity"] for day in forecast[:3]] or [0])
    messages: List[Dict[str, str]] = []

    if heavy_rain_hours is not None or next_3_day_rain >= crop_profile["heavy_rain_mm"]:
        messages.append(
            {
                "title": "Heavy rain decision",
                "message": f"Heavy rain expected {_time_phrase(hours=heavy_rain_hours, days=2 if heavy_rain_hours is None else None)} -> Avoid fertilizer application and keep drainage ready.",
            }
        )
    elif rain_hours is not None or next_3_day_prob >= 65:
        messages.append(
            {
                "title": "Rainfall decision",
                "message": f"Rain expected {_time_phrase(hours=rain_hours, days=2 if rain_hours is None else None)} -> Delay irrigation and recheck soil after the rain window.",
            }
        )
    else:
        messages.append(
            {
                "title": "Rainfall decision",
                "message": "Low rainfall predicted for next 1 to 3 days -> Irrigation is likely required if the field is dry.",
            }
        )

    if (rain_hours is not None or next_3_day_prob >= 60) and max(current["humidity"], next_3_day_humidity) >= crop_profile["humidity_disease"]:
        messages.append(
            {
                "title": "Fungal disease watch",
                "message": "Rainfall and high humidity together increase fungal disease risk -> Keep canopy dry and monitor leaves closely.",
            }
        )

    if crop_key == "rice" and next_3_day_prob < 45:
        messages.append(
            {
                "title": "Rice water need",
                "message": "Low rainfall predicted for rice -> Maintain standing water or schedule irrigation soon.",
            }
        )
    elif crop_key == "wheat" and crop_stage.strip().lower() == "harvesting" and (rain_hours is not None or next_3_day_prob >= 55):
        messages.append(
            {
                "title": "Wheat harvest risk",
                "message": f"Rain expected {_time_phrase(hours=rain_hours, days=2 if rain_hours is None else None)} during wheat harvest -> Crop quality damage risk is higher.",
            }
        )
    elif crop_profile.get("crop_family") == "vegetable" and max(day["temperature_max"] for day in forecast[:3] or [{"temperature_max": current["temperature"]}]) >= crop_profile["heatwave_temp"]:
        messages.append(
            {
                "title": "Vegetable stress watch",
                "message": "High temperature for vegetables can cause water stress -> Use timely irrigation and avoid midday spraying.",
            }
        )

    primary_message = messages[0]["message"]
    return {"primary_message": primary_message, "messages": messages}


def assess_climate_risk(
    crop_name: str,
    crop_stage: str,
    soil_type: str,
    soil_moisture: Optional[float],
    current: Dict[str, Any],
    forecast: List[Dict[str, Any]],
    hourly: Dict[str, Any],
) -> Dict[str, Any]:
    crop_profile = _crop_profile(crop_name)
    stage_profile = _stage_profile(crop_stage)
    soil_factor = _soil_factor(soil_type)
    moisture_value = _safe_float(soil_moisture, default=-1)

    next_2_days = forecast[:2]
    next_3_days = forecast[:3]
    next_5_days = forecast[:5]
    risk_score = 0
    signals: List[Dict[str, Any]] = []

    peak_rain = max([day["rainfall_mm"] for day in next_2_days] or [0])
    peak_rain_probability = max([day["rainfall_probability"] for day in next_2_days] or [0])
    heavy_rain_hours = _hours_until(hourly.get("precipitation_probability", [])[:48], 85, ">=")
    rain_hours = _hours_until(hourly.get("precipitation_probability", [])[:48], 65, ">=")
    if peak_rain >= crop_profile["heavy_rain_mm"] or peak_rain_probability >= 82:
        severity = min(30, int((peak_rain * 0.45) + (peak_rain_probability * 0.15)))
        risk_score += severity
        signals.append(
            {
                "title": "Heavy rainfall",
                "severity": severity,
                "color": "critical" if severity >= 24 else "high",
                "message": f"Heavy rainfall expected {_time_phrase(hours=heavy_rain_hours, days=2 if heavy_rain_hours is None else None)}. Delay irrigation and keep drainage open.",
            }
        )
    elif rain_hours is not None and peak_rain_probability >= 65:
        severity = min(16, int(peak_rain_probability * 0.16))
        risk_score += severity
        signals.append(
            {
                "title": "Rain window",
                "severity": severity,
                "color": "medium",
                "message": f"Rain expected {_time_phrase(hours=rain_hours)}. Delay irrigation until the rain window is over.",
            }
        )

    hottest_day = max([day["temperature_max"] for day in next_3_days] or [0])
    heat_threshold = crop_profile["heatwave_temp"] / stage_profile["heat_sensitivity"]
    hot_day_index = next((index + 1 for index, day in enumerate(next_3_days) if day["temperature_max"] >= heat_threshold), None)
    if hottest_day >= heat_threshold:
        severity = min(28, int((hottest_day - heat_threshold + 6) * 4.2))
        risk_score += severity
        signals.append(
            {
                "title": "Heatwave",
                "severity": severity,
                "color": "critical" if severity >= 22 else "high",
                "message": f"Heatwave expected {_time_phrase(days=hot_day_index or 2)}. Provide moisture support and avoid midday spraying.",
            }
        )

    five_day_rain = sum(day["rainfall_mm"] for day in next_5_days)
    average_humidity = sum(day["humidity"] for day in next_5_days) / max(len(next_5_days), 1)
    dry_day_count = sum(1 for day in next_3_days if day["rainfall_probability"] <= 25 and day["rainfall_mm"] <= 1)
    if five_day_rain <= (8 * soil_factor) and hottest_day >= 33:
        severity = 18
        if 0 <= moisture_value < 35:
            severity += 10
        elif 35 <= moisture_value < 50:
            severity += 5
        risk_score += severity
        signals.append(
            {
                "title": "Drought risk",
                "severity": severity,
                "color": "high" if severity >= 24 else "medium",
                "message": f"Dry conditions expected for next {max(dry_day_count, 3)} days. Check soil moisture and plan irrigation carefully.",
            }
        )

    humidity_trigger = crop_profile["humidity_disease"]
    if current["humidity"] >= humidity_trigger or average_humidity >= humidity_trigger:
        severity = min(20, int(((max(current["humidity"], average_humidity) - humidity_trigger) + 8) * 1.8))
        risk_score += severity
        signals.append(
            {
                "title": "High humidity disease risk",
                "severity": severity,
                "color": "high" if severity >= 15 else "medium",
                "message": f"High humidity expected {_time_phrase(days=2)}. Disease pressure may rise, especially where leaves stay wet.",
            }
        )

    peak_wind = max([day["wind_speed"] for day in next_2_days] or [0])
    wind_limit = 28 / stage_profile["wind_sensitivity"]
    windy_hours = _hours_until(hourly.get("wind_speed", [])[:48], wind_limit, ">=")
    if peak_wind >= wind_limit:
        severity = min(16, int((peak_wind - wind_limit + 4) * 1.6))
        risk_score += severity
        signals.append(
            {
                "title": "Strong winds",
                "severity": severity,
                "color": "medium" if severity < 14 else "high",
                "message": f"Strong winds expected {_time_phrase(hours=windy_hours, days=2 if windy_hours is None else None)}. Avoid spraying during windy hours.",
            }
        )

    risk_score = max(0, min(100, risk_score))

    if risk_score >= 70:
        alert_level = "High"
        color = "high"
    elif risk_score >= 30:
        alert_level = "Moderate"
        color = "moderate"
    else:
        alert_level = "Low"
        color = "low"

    ranked_signals = sorted(signals, key=lambda item: item["severity"], reverse=True)
    top_signal = ranked_signals[0] if ranked_signals else None
    summary = top_signal["message"] if top_signal else "Weather risk is currently manageable. Continue routine field checks."

    return {
        "risk_score": risk_score,
        "alert_level": alert_level,
        "color": color,
        "summary": summary,
        "signals": ranked_signals,
        "display_label": f"{alert_level} Risk ({risk_score}/100)",
    }


def build_confidence_score(current: Dict[str, Any], forecast: List[Dict[str, Any]], hourly: Dict[str, Any]) -> Dict[str, Any]:
    available_components = 0
    if current:
        available_components += 1
    if forecast:
        available_components += 1
    if hourly.get("precipitation_probability"):
        available_components += 1

    coverage_score = (available_components / 3) * 55
    temperature_stability = max(0, 20 - _max_abs_change([day["temperature_max"] for day in forecast[:4]]) * 2.2)
    rain_stability = max(0, 15 - (_max_abs_change([day["rainfall_probability"] for day in forecast[:4]]) * 0.25))
    consistency_bonus = 5 if len(forecast) >= 5 and len(hourly.get("precipitation_probability", [])) >= 24 else 0
    score = int(round(max(55, min(95, coverage_score + temperature_stability + rain_stability + consistency_bonus))))

    if score >= 88:
        label = "Very High"
    elif score >= 80:
        label = "High"
    elif score >= 70:
        label = "Good"
    else:
        label = "Moderate"

    return {"score": score, "label": label, "text": f"Confidence Level: {score}% ({label})"}


def generate_crop_advisory(
    crop_name: str,
    crop_stage: str,
    soil_type: str,
    soil_moisture: Optional[float],
    current: Dict[str, Any],
    forecast: List[Dict[str, Any]],
    hourly: Dict[str, Any],
    risk: Dict[str, Any],
    rainfall_intelligence: Dict[str, Any],
) -> Dict[str, str]:
    crop_profile = _crop_profile(crop_name)
    crop_key = _crop_key(crop_name)
    stage_profile = _stage_profile(crop_stage)
    soil_factor = _soil_factor(soil_type)
    moisture_value = _safe_float(soil_moisture, default=-1)
    next_2_days = forecast[:2]
    next_3_days = forecast[:3]
    next_5_days = forecast[:5]

    rain_soon = max([day["rainfall_probability"] for day in next_2_days] or [0]) >= 65
    heavy_rain_soon = max([day["rainfall_mm"] for day in next_2_days] or [0]) >= 30
    hot_window = max([day["temperature_max"] for day in next_3_days] or [0]) >= crop_profile["heatwave_temp"]
    humid_window = max([day["humidity"] for day in next_3_days] or [0]) >= crop_profile["humidity_disease"]
    windy_window = max([day["wind_speed"] for day in next_2_days] or [0]) >= 25
    dry_window = sum(day["rainfall_mm"] for day in next_5_days) <= (10 * soil_factor)
    rain_hours = _hours_until(hourly.get("precipitation_probability", [])[:48], 65, ">=")

    why_advice_parts: List[str] = []

    if heavy_rain_soon:
        irrigation = "Heavy rain expected soon, so delay irrigation and check the field again after water drains."
        why_advice_parts.append(f"heavy rain forecast in next 48 hours ({max(day['rainfall_mm'] for day in next_2_days)} mm)")
    elif rain_soon:
        irrigation = f"Rain expected {_time_phrase(hours=rain_hours, days=2 if rain_hours is None else None)}, so delay irrigation for now."
        why_advice_parts.append(f"high rainfall probability ({max(day['rainfall_probability'] for day in next_2_days)}%)")
    elif crop_key == "rice" and (dry_window or current["rainfall_probability"] < 35):
        irrigation = "Low rainfall predicted for rice, so maintain standing water or plan irrigation within the next day."
        why_advice_parts.append(f"low rainfall support for rice ({current['rainfall_probability']}% rain chance)")
    elif 0 <= moisture_value < 35 or (dry_window and current["temperature"] >= 32):
        irrigation = f"Irrigation is required because {crop_name or 'the crop'} may lose moisture quickly under these dry conditions."
        why_advice_parts.append(f"low soil moisture ({moisture_value if moisture_value >= 0 else 'not provided'}%) and dry forecast")
    elif 35 <= moisture_value < 55 and hot_window and stage_profile["water_need"] >= 1:
        irrigation = "Give moderate irrigation in the cooler part of the day to reduce heat stress."
        why_advice_parts.append(f"high temperature trend ({max(day['temperature_max'] for day in next_3_days)}°C)")
    else:
        irrigation = "Current moisture situation looks stable. Avoid extra irrigation unless the topsoil starts drying."
        why_advice_parts.append("balanced rainfall and moisture conditions")

    if heavy_rain_soon:
        fertilizer = "Heavy rain expected, so avoid fertilizer application until the soil drains and nutrients will not wash away."
    elif rain_soon:
        fertilizer = "Delay fertilizer application because near-term rainfall may reduce fertilizer efficiency."
    elif hot_window and current["humidity"] < 45:
        fertilizer = "Avoid fertilizer during peak heat. Apply later with enough soil moisture."
    else:
        fertilizer = "Fertilizer timing looks acceptable in the next 1 to 2 days if the field is not wet."

    if windy_window:
        pesticide = "Avoid pesticide spraying during windy periods because spray drift will increase."
    elif humid_window or current["humidity"] >= crop_profile["humidity_disease"]:
        pesticide = "Humidity is high, so spray only in a dry morning window if disease symptoms appear."
    elif rain_soon:
        pesticide = "Wait until the rain window passes before spraying so chemicals are not washed off."
    else:
        pesticide = "Spraying conditions look acceptable. Use the calmer early-morning period for better coverage."

    if crop_stage.strip().lower() == "harvesting":
        if crop_key == "wheat" and rain_soon:
            harvesting = "Rain during wheat harvest can damage grain quality, so harvest early if the crop is mature."
        elif heavy_rain_soon:
            harvesting = "Advance harvesting if the crop is mature because upcoming rain can reduce quality and storage life."
        elif hot_window and dry_window:
            harvesting = "Harvest during the cooler part of the day and move produce quickly to shade."
        else:
            harvesting = "Harvesting conditions are reasonably stable. Keep produce protected from direct sun."
    else:
        if heavy_rain_soon:
            harvesting = "Avoid major harvest operations until the heavy rain risk becomes lower."
        else:
            harvesting = "No immediate harvest pressure from weather. Focus on crop protection and moisture balance."

    if crop_key == "rice" and humid_window:
        disease_prevention = "Rice fields face higher fungal and leaf disease risk in high humidity. Improve airflow and monitor for lesions."
        why_advice_parts.append(f"high humidity for rice ({max(day['humidity'] for day in next_3_days)}%)")
    elif crop_profile.get("crop_family") == "vegetable" and hot_window:
        disease_prevention = "Vegetables may face water stress under high temperature. Keep soil moisture even and reduce midday stress."
        why_advice_parts.append(f"vegetable heat stress risk ({max(day['temperature_max'] for day in next_3_days)}°C)")
    elif humid_window:
        disease_prevention = "Rainfall and humidity together can increase fungal pressure. Improve airflow and avoid evening irrigation."
        why_advice_parts.append(f"high humidity ({max(day['humidity'] for day in next_3_days)}%)")
    elif hot_window and dry_window:
        disease_prevention = "Watch for heat stress, leaf curl, and mite activity. Maintain even soil moisture."
        why_advice_parts.append("hot and dry forecast pattern")
    else:
        disease_prevention = "Keep routine scouting active and remove damaged or infected plant parts quickly."

    explanation = "Based on " + " and ".join(why_advice_parts[:3]) + "."

    return {
        "overview": f"{rainfall_intelligence['primary_message']} {risk['summary']}",
        "irrigation": irrigation,
        "fertilizer": fertilizer,
        "pesticide": pesticide,
        "harvesting": harvesting,
        "disease_prevention": disease_prevention,
        "why_this_advice": explanation,
    }


def build_climate_report(form_data: ClimateInput) -> Dict[str, Any]:
    live_data = fetch_live_climate(form_data.location, forecast_days=7)
    rainfall_intelligence = build_rainfall_intelligence(
        crop_name=form_data.crop_name,
        crop_stage=form_data.crop_stage,
        current=live_data["current"],
        forecast=live_data["forecast"],
        hourly=live_data["hourly"],
    )
    risk = assess_climate_risk(
        crop_name=form_data.crop_name,
        crop_stage=form_data.crop_stage,
        soil_type=form_data.soil_type,
        soil_moisture=form_data.soil_moisture,
        current=live_data["current"],
        forecast=live_data["forecast"],
        hourly=live_data["hourly"],
    )
    advisory = generate_crop_advisory(
        crop_name=form_data.crop_name,
        crop_stage=form_data.crop_stage,
        soil_type=form_data.soil_type,
        soil_moisture=form_data.soil_moisture,
        current=live_data["current"],
        forecast=live_data["forecast"],
        hourly=live_data["hourly"],
        risk=risk,
        rainfall_intelligence=rainfall_intelligence,
    )
    confidence = build_confidence_score(
        current=live_data["current"],
        forecast=live_data["forecast"],
        hourly=live_data["hourly"],
    )

    return {
        "location": live_data["location_label"],
        "timezone": live_data["timezone"],
        "current": live_data["current"],
        "forecast": live_data["forecast"],
        "rainfall_intelligence": rainfall_intelligence,
        "risk": risk,
        "advisory": advisory,
        "confidence": confidence,
        "chart": {
            "labels": [day["label"] for day in live_data["forecast"]],
            "temperature_max": [day["temperature_max"] for day in live_data["forecast"]],
            "temperature_min": [day["temperature_min"] for day in live_data["forecast"]],
            "rainfall_probability": [day["rainfall_probability"] for day in live_data["forecast"]],
            "rainfall_mm": [day["rainfall_mm"] for day in live_data["forecast"]],
        },
        "generated_at": datetime.now().strftime("%d %b %Y, %I:%M %p"),
    }
