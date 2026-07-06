import json
import os
import sqlite3
import hashlib
import math
import shutil
import tempfile
from datetime import datetime
from urllib.error import URLError
from urllib.request import urlopen

from flask import Flask, jsonify, render_template, request, redirect, send_from_directory, url_for
from PIL import Image, ImageFilter, ImageStat
from werkzeug.utils import secure_filename

import numpy as np

try:
    import tensorflow as tf
    from tensorflow import keras
except ImportError:
    tf = None
    keras = None

try:
    import mysql.connector
except ImportError:
    mysql = None

APP_ROOT = os.path.dirname(os.path.abspath(__file__))
SOURCE_DATABASE_PATH = os.path.join(APP_ROOT, "farmer.db")
RUNTIME_DATABASE_PATH = (
    os.path.join(tempfile.gettempdir(), "agrinova-farmer.db")
    if os.getenv("VERCEL")
    else SOURCE_DATABASE_PATH
)

# Vercel Functions can write only to their temporary directory. Keep the
# bundled demo database as the seed and use a writable copy at runtime.
if os.getenv("VERCEL") and not os.path.exists(RUNTIME_DATABASE_PATH):
    shutil.copy2(SOURCE_DATABASE_PATH, RUNTIME_DATABASE_PATH)

_sqlite_connect = sqlite3.connect


def _connect_runtime_database(database, *args, **kwargs):
    if database == "farmer.db":
        database = RUNTIME_DATABASE_PATH
    return _sqlite_connect(database, *args, **kwargs)


sqlite3.connect = _connect_runtime_database

# Import new modules for enhanced features
try:
    from notifications import notification_manager
except ImportError:
    notification_manager = None

try:
    from advisory_engine import CropSuitabilityAnalyzer, AdvancedRiskAnalyzer
except ImportError:
    CropSuitabilityAnalyzer = None
    AdvancedRiskAnalyzer = None

try:
    from farm_intelligence_engine import farm_engine
except ImportError:
    farm_engine = None

try:
    from climate_intelligence_engine import ClimateInput, ClimateIntelligenceError, build_climate_report
except ImportError:
    ClimateInput = None
    ClimateIntelligenceError = Exception
    build_climate_report = None

try:
    from pest_disease_database import knowledge_base
except ImportError:
    knowledge_base = None

app = Flask(__name__)

WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "")
DISEASE_UPLOAD_FOLDER = (
    os.path.join(tempfile.gettempdir(), "agrinova-disease-scans")
    if os.getenv("VERCEL")
    else os.path.join(APP_ROOT, "static", "uploads", "disease_scans")
)
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
PLANT_MODEL_PATH = os.path.join(APP_ROOT, "models", "plant_disease_model.keras")
PLANT_LABELS_PATH = os.path.join(APP_ROOT, "models", "plant_disease_labels.json")
PLANT_MODEL_SIZE = (224, 224)
PLANT_DISEASE_MODEL = None
PLANT_DISEASE_LABELS = None

DEFAULT_PLANT_DISEASE_LABELS = [
    "Apple___Apple_scab",
    "Apple___Black_rot",
    "Apple___healthy",
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot",
    "Corn_(maize)___Common_rust_",
    "Corn_(maize)___Northern_Leaf_Blight",
    "Corn_(maize)___healthy",
    "Grape___Black_rot",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)",
    "Grape___healthy",
    "Pepper,_bell___Bacterial_spot",
    "Pepper,_bell___healthy",
    "Potato___Early_blight",
    "Potato___Late_blight",
    "Potato___healthy",
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite",
    "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus",
    "Tomato___healthy"
]

CROP_ALIASES = {
    "tomato": "Tomato",
    "potato": "Potato",
    "corn": "Corn_(maize)",
    "maize": "Corn_(maize)",
    "apple": "Apple",
    "grape": "Grape",
    "pepper": "Pepper,_bell",
    "bell pepper": "Pepper,_bell",
    "bellpepper": "Pepper,_bell"
}

CROP_OPTIONS = [
    ("Tomato", "Tomato"),
    ("Potato", "Potato"),
    ("Corn_(maize)", "Corn"),
    ("Apple", "Apple"),
]


def get_mysql_connection():
    if mysql is None:
        return None

    try:
        return mysql.connector.connect(
            host=os.getenv("MYSQL_HOST", "localhost"),
            user=os.getenv("MYSQL_USER", "root"),
            password=os.getenv("MYSQL_PASSWORD", ""),
            database=os.getenv("MYSQL_DATABASE", "farmer_productivity")
        )
    except Exception:
        return None


def table_exists(cursor, table_name, mysql_mode=False):
    if mysql_mode:
        cursor.execute("SHOW TABLES LIKE %s", (table_name,))
        return cursor.fetchone() is not None

    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,)
    )
    return cursor.fetchone() is not None


def fetch_optional_single_value(cursor, query, params=None, default=None):
    params = params or ()
    cursor.execute(query, params)
    row = cursor.fetchone()
    if not row:
        return default

    if isinstance(row, dict):
        return next(iter(row.values()))

    return row[0]


def fetch_admin_panel_data():
    conn = sqlite3.connect('farmer.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        farmers_query = """
            SELECT
                f.farmer_id,
                f.name,
                f.email,
                f.phone,
                f.village,
                f.district,
                f.state,
                (
                    SELECT c.crop_name
                    FROM crops c
                    WHERE c.farmer_id = f.farmer_id
                    ORDER BY c.crop_id DESC
                    LIMIT 1
                ) AS crop_name,
                (
                    SELECT c.season
                    FROM crops c
                    WHERE c.farmer_id = f.farmer_id
                    ORDER BY c.crop_id DESC
                    LIMIT 1
                ) AS season,
                (
                    SELECT c.crop_status
                    FROM crops c
                    WHERE c.farmer_id = f.farmer_id
                    ORDER BY c.crop_id DESC
                    LIMIT 1
                ) AS crop_status,
                (
                    SELECT c.expected_yield
                    FROM crops c
                    WHERE c.farmer_id = f.farmer_id
                    ORDER BY c.crop_id DESC
                    LIMIT 1
                ) AS expected_yield,
                (
                    SELECT c.actual_yield
                    FROM crops c
                    WHERE c.farmer_id = f.farmer_id
                    ORDER BY c.crop_id DESC
                    LIMIT 1
                ) AS actual_yield,
                (
                    SELECT l.land_area
                    FROM lands l
                    WHERE l.farmer_id = f.farmer_id
                    ORDER BY l.land_id DESC
                    LIMIT 1
                ) AS land_area,
                (
                    SELECT l.soil_type
                    FROM lands l
                    WHERE l.farmer_id = f.farmer_id
                    ORDER BY l.land_id DESC
                    LIMIT 1
                ) AS soil_type,
                (
                    SELECT l.irrigation_type
                    FROM lands l
                    WHERE l.farmer_id = f.farmer_id
                    ORDER BY l.land_id DESC
                    LIMIT 1
                ) AS irrigation_type,
                (
                    SELECT l.ph_value
                    FROM lands l
                    WHERE l.farmer_id = f.farmer_id
                    ORDER BY l.land_id DESC
                    LIMIT 1
                ) AS ph_value,
                (
                    SELECT a.expense
                    FROM analytics a
                    WHERE a.farmer_id = f.farmer_id
                    ORDER BY a.analytics_id DESC
                    LIMIT 1
                ) AS expense,
                (
                    SELECT a.income
                    FROM analytics a
                    WHERE a.farmer_id = f.farmer_id
                    ORDER BY a.analytics_id DESC
                    LIMIT 1
                ) AS income,
                (
                    SELECT a.productivity
                    FROM analytics a
                    WHERE a.farmer_id = f.farmer_id
                    ORDER BY a.analytics_id DESC
                    LIMIT 1
                ) AS productivity,
                (
                    SELECT a.profit
                    FROM analytics a
                    WHERE a.farmer_id = f.farmer_id
                    ORDER BY a.analytics_id DESC
                    LIMIT 1
                ) AS profit,
                (
                    SELECT a.report_date
                    FROM analytics a
                    WHERE a.farmer_id = f.farmer_id
                    ORDER BY a.analytics_id DESC
                    LIMIT 1
                ) AS report_date
            FROM farmers f
            ORDER BY f.name ASC
        """
        cursor.execute(farmers_query)
        raw_farmers = cursor.fetchall()
        farmers = [dict(row) for row in raw_farmers]

        total_farmers = len(farmers)
        total_land_area = round(sum(float(f.get("land_area") or 0) for f in farmers), 2)
        profits = [float(f.get("profit") or 0) for f in farmers if f.get("profit") is not None]
        productivities = [float(f.get("productivity") or 0) for f in farmers if f.get("productivity") is not None]
        incomes = [float(f.get("income") or 0) for f in farmers if f.get("income") is not None]
        expenses = [float(f.get("expense") or 0) for f in farmers if f.get("expense") is not None]

        for farmer in farmers:
            expected_yield = float(farmer.get("expected_yield") or 0)
            actual_yield = float(farmer.get("actual_yield") or 0)
            land_area = float(farmer.get("land_area") or 0)
            profit = float(farmer.get("profit") or 0)
            income = float(farmer.get("income") or 0)
            productivity = float(farmer.get("productivity") or 0)

            farmer["yield_gap"] = round(actual_yield - expected_yield, 2)
            farmer["yield_per_acre"] = round(actual_yield / land_area, 2) if land_area else 0
            farmer["profit_margin"] = round((profit / income) * 100, 2) if income else 0

            if productivity >= 92 and profit >= 18000:
                farmer["health_signal"] = "Strong"
            elif productivity >= 88 and profit >= 12000:
                farmer["health_signal"] = "Stable"
            else:
                farmer["health_signal"] = "Needs attention"

        total_profit = round(sum(profits), 2)
        avg_profit = round(total_profit / len(profits), 2) if profits else 0
        avg_productivity = round(sum(productivities) / len(productivities), 2) if productivities else 0
        avg_income = round(sum(incomes) / len(incomes), 2) if incomes else 0
        avg_expense = round(sum(expenses) / len(expenses), 2) if expenses else 0

        cursor.execute("""
            SELECT crop_name AS label, COUNT(*) AS total
            FROM crops
            GROUP BY crop_name
            ORDER BY total DESC, crop_name ASC
        """)
        crop_distribution = [dict(row) for row in cursor.fetchall()]

        cursor.execute("""
            SELECT soil_type AS label, COUNT(*) AS total
            FROM lands
            GROUP BY soil_type
            ORDER BY total DESC, soil_type ASC
        """)
        soil_distribution = [dict(row) for row in cursor.fetchall()]

        cursor.execute("""
            SELECT irrigation_type AS label, COUNT(*) AS total, ROUND(AVG(ph_value), 2) AS avg_ph
            FROM lands
            GROUP BY irrigation_type
            ORDER BY total DESC, irrigation_type ASC
        """)
        irrigation_breakdown = [dict(row) for row in cursor.fetchall()]

        cursor.execute("""
            SELECT season AS label, COUNT(*) AS total
            FROM crops
            GROUP BY season
            ORDER BY total DESC, season ASC
        """)
        season_distribution = [dict(row) for row in cursor.fetchall()]

        cursor.execute("""
            SELECT
                l.irrigation_type AS label,
                ROUND(AVG(a.productivity), 2) AS productivity
            FROM lands l
            JOIN analytics a ON a.farmer_id = l.farmer_id
            GROUP BY l.irrigation_type
            ORDER BY productivity DESC, l.irrigation_type ASC
        """)
        irrigation_productivity = [dict(row) for row in cursor.fetchall()]

        priority_farmers = sorted(
            farmers,
            key=lambda item: (
                float(item.get("profit") or 0),
                float(item.get("productivity") or 0),
                float(item.get("yield_gap") or 0)
            )
        )[:5]

        best_farmer = max(
            farmers,
            key=lambda item: (
                float(item.get("profit") or 0),
                float(item.get("productivity") or 0)
            ),
            default=None
        )

        top_crop = crop_distribution[0] if crop_distribution else {"label": "No crop data", "total": 0}
        dominant_soil = soil_distribution[0] if soil_distribution else {"label": "No soil data", "total": 0}
        best_irrigation = irrigation_productivity[0] if irrigation_productivity else {"label": "No irrigation data", "productivity": 0}
        low_performance_count = sum(1 for farmer in farmers if farmer["health_signal"] == "Needs attention")

        disease_summary = {
            "total_scans": 0,
            "high_severity_cases": 0,
            "latest_scan": None
        }
        if table_exists(cursor, "disease_scan_logs"):
            disease_summary["total_scans"] = fetch_optional_single_value(
                cursor,
                "SELECT COUNT(*) FROM disease_scan_logs",
                default=0
            ) or 0
            disease_summary["high_severity_cases"] = fetch_optional_single_value(
                cursor,
                "SELECT COUNT(*) FROM disease_scan_logs WHERE LOWER(COALESCE(severity_level, '')) IN ('high', 'severe', 'critical')",
                default=0
            ) or 0
            disease_summary["latest_scan"] = fetch_optional_single_value(
                cursor,
                "SELECT analyzed_at FROM disease_scan_logs ORDER BY analyzed_at DESC LIMIT 1",
                default=None
            )

        climate_summary = {
            "total_logs": 0,
            "avg_risk_score": 0,
            "high_risk_logs": 0
        }
        if table_exists(cursor, "climate_logs"):
            climate_summary["total_logs"] = fetch_optional_single_value(
                cursor,
                "SELECT COUNT(*) FROM climate_logs",
                default=0
            ) or 0
            climate_summary["avg_risk_score"] = round(float(fetch_optional_single_value(
                cursor,
                "SELECT AVG(risk_score) FROM climate_logs",
                default=0
            ) or 0), 2)
            climate_summary["high_risk_logs"] = fetch_optional_single_value(
                cursor,
                "SELECT COUNT(*) FROM climate_logs WHERE risk_score >= 70",
                default=0
            ) or 0

        insights = [
            {
                "title": "Top-performing farmer",
                "severity": "positive",
                "icon": "fa-solid fa-trophy",
                "detail": (
                    f"{best_farmer['name']} is leading with Rs. {float(best_farmer.get('profit') or 0):.0f} profit "
                    f"and {float(best_farmer.get('productivity') or 0):.2f}% productivity."
                ) if best_farmer and best_farmer.get("profit") is not None else "No profitability data is available yet."
            },
            {
                "title": "Immediate intervention queue",
                "severity": "warning",
                "icon": "fa-solid fa-triangle-exclamation",
                "detail": (
                    f"{low_performance_count} farmers are below the current healthy threshold. "
                    f"Prioritize coaching on yield recovery, irrigation timing, and input planning."
                ) if total_farmers else "No farmer records are available to assess performance."
            },
            {
                "title": "Crop planning signal",
                "severity": "info",
                "icon": "fa-solid fa-seedling",
                "detail": f"{top_crop['label']} is the most common crop across {top_crop['total']} farmer records, making it the best candidate for bulk advisory and market planning."
            },
            {
                "title": "Resource pattern",
                "severity": "info",
                "icon": "fa-solid fa-droplet",
                "detail": f"{dominant_soil['label']} is the dominant soil type, while {best_irrigation['label']} irrigation is showing the best average productivity at {float(best_irrigation.get('productivity') or 0):.2f}%."
            },
            {
                "title": "Risk monitoring coverage",
                "severity": "neutral",
                "icon": "fa-solid fa-shield-heart",
                "detail": (
                    f"{disease_summary['total_scans']} disease scans and {climate_summary['total_logs']} climate logs are available. "
                    f"High-risk items: {disease_summary['high_severity_cases']} severe disease cases and {climate_summary['high_risk_logs']} climate alerts."
                ) if (disease_summary["total_scans"] or climate_summary["total_logs"])
                else "No disease or climate risk logs have been captured yet. Admin teams can use the panel to monitor adoption once those modules are used."
            }
        ]

        action_summary = {
            "total_farmers": total_farmers,
            "total_land_area": total_land_area,
            "total_profit": total_profit,
            "avg_profit": avg_profit,
            "avg_productivity": avg_productivity,
            "avg_income": avg_income,
            "avg_expense": avg_expense,
            "top_crop": top_crop["label"],
            "dominant_soil": dominant_soil["label"],
            "low_performance_count": low_performance_count
        }

        return {
            "overview": action_summary,
            "farmers": farmers,
            "priority_farmers": priority_farmers,
            "insights": insights,
            "crop_distribution": crop_distribution,
            "soil_distribution": soil_distribution,
            "irrigation_breakdown": irrigation_breakdown,
            "season_distribution": season_distribution,
            "irrigation_productivity": irrigation_productivity,
            "disease_summary": disease_summary,
            "climate_summary": climate_summary
        }
    finally:
        cursor.close()
        conn.close()


def fetch_weather_api(location):
    if not WEATHER_API_KEY:
        return None

    current_url = (
        "https://api.openweathermap.org/data/2.5/weather"
        f"?q={location}&appid={WEATHER_API_KEY}&units=metric"
    )
    forecast_url = (
        "https://api.openweathermap.org/data/2.5/forecast"
        f"?q={location}&appid={WEATHER_API_KEY}&units=metric"
    )

    try:
        with urlopen(current_url, timeout=8) as response:
            current = json.loads(response.read().decode("utf-8"))

        if str(current.get("cod")) != "200":
            return None

        rainfall = 0
        try:
            with urlopen(forecast_url, timeout=8) as response:
                forecast = json.loads(response.read().decode("utf-8"))
            first_forecast = forecast.get("list", [{}])[0]
            rainfall = round(float(first_forecast.get("pop", 0)) * 100, 2)
        except (URLError, TimeoutError, ValueError, KeyError):
            rainfall = 0

        return {
            "temperature": round(float(current["main"]["temp"]), 2),
            "humidity": float(current["main"]["humidity"]),
            "rainfall": rainfall,
            "wind_speed": round(float(current.get("wind", {}).get("speed", 0)), 2),
            "condition": current.get("weather", [{}])[0].get("description", "Current weather")
        }
    except (URLError, TimeoutError, ValueError, KeyError):
        return None


def normalize_moisture_value(moisture):
    moisture_raw = moisture if moisture not in [None, ""] else "Medium"
    moisture_text = str(moisture_raw).strip().lower()

    if moisture_text.replace(".", "", 1).isdigit():
        moisture_value = float(moisture_text)
        if moisture_value < 35:
            return "Low"
        if moisture_value <= 65:
            return "Medium"
        return "Good"

    if moisture_text in ["low", "dry", "very low", "below normal"]:
        return "Low"
    if moisture_text in ["high", "good", "wet", "moist", "adequate"]:
        return "Good"
    return "Medium"


def generate_risk_prediction(crop, soil_type, moisture, irrigation_type, temperature, humidity, rainfall, wind_speed):
    crop_name = (crop or "crop").strip()
    soil = (soil_type or "Unknown").strip()
    soil_key = soil.lower()
    irrigation = (irrigation_type or "available irrigation").strip()
    irrigation_key = irrigation.lower()
    moisture_level = normalize_moisture_value(moisture)
    moisture_key = moisture_level.lower()

    temperature = float(temperature or 0)
    humidity = float(humidity or 0)
    rainfall = float(rainfall or 0)
    wind_speed = float(wind_speed or 0)

    risk_score = 10
    factors = []
    supportive_factors = []

    def add_factor(title, reason, severity, points):
        factors.append({
            "title": title,
            "reason": reason,
            "severity": severity,
            "points": points
        })

    def add_supportive_factor(title, reason):
        supportive_factors.append({
            "title": title,
            "reason": reason,
            "severity": "Low",
            "points": 0
        })

    if temperature >= 40:
        risk_score += 25
        add_factor("Extreme Heat", f"Temperature is {format_temperature(temperature)}, which can cause rapid crop stress.", "High", 25)
    elif temperature >= 36:
        risk_score += 18
        add_factor("High Temperature", f"Temperature is {format_temperature(temperature)}, increasing evaporation pressure.", "High", 18)
    elif temperature >= 32:
        risk_score += 10
        add_factor("Warm Conditions", f"Temperature is {format_temperature(temperature)}, so moisture can drop faster.", "Monitor", 10)
    else:
        add_supportive_factor("Stable Temperature Conditions", f"Temperature is {format_temperature(temperature)}, which is within a manageable range for routine field monitoring.")

    if humidity <= 20:
        risk_score += 20
        add_factor("Very Low Humidity", f"Humidity is {format_percent(humidity)}, increasing moisture loss from crop and soil.", "High", 20)
    elif humidity <= 35:
        risk_score += 12
        add_factor("Low Humidity", f"Humidity is {format_percent(humidity)}, so the field may dry faster.", "Monitor", 12)
    elif humidity >= 85:
        risk_score += 15
        add_factor("High Humidity", f"Humidity is {format_percent(humidity)}, raising fungal disease watch level.", "Monitor", 15)
    else:
        add_supportive_factor("Balanced Humidity", f"Humidity is {format_percent(humidity)}, supporting stable crop transpiration under current conditions.")

    if rainfall == 0 and temperature >= 35:
        risk_score += 15
        add_factor("No Rainfall Expected", f"Rainfall probability is {format_percent(rainfall)} while heat is high.", "High", 15)
    if rainfall < 20 and moisture_key == "low":
        risk_score += 15
        add_factor("Low Moisture", f"Soil moisture is {moisture_level} and rainfall probability is only {format_percent(rainfall)}.", "High", 15)
    if rainfall > 75:
        risk_score += 20
        add_factor("Heavy Rainfall Risk", f"Rainfall probability is {format_percent(rainfall)}, so waterlogging risk may rise.", "High", 20)
    elif 50 <= rainfall <= 75:
        risk_score += 10
        add_factor("Rainfall Watch", f"Rainfall probability is {format_percent(rainfall)}; field operations need timing control.", "Monitor", 10)
    elif rainfall < 20:
        add_factor("Low Rainfall", f"Rainfall probability is {format_percent(rainfall)}, so moisture should be watched if heat increases.", "Monitor", 6)
        risk_score += 6
    else:
        add_supportive_factor("Useful Rainfall Window", f"Rainfall probability is {format_percent(rainfall)}, which may reduce immediate irrigation pressure if soil remains moist.")

    if moisture_key == "low":
        risk_score += 15
        add_factor("Low Soil Moisture", "Current soil moisture is low, increasing crop stress risk.", "High", 15)
    elif moisture_key == "medium":
        risk_score += 5
        add_factor("Moderate Soil Moisture", "Moderate soil moisture may require monitoring if temperature increases.", "Monitor", 5)
    else:
        risk_score -= 3
        add_supportive_factor("Good Soil Moisture", "Soil moisture is currently good, reducing immediate crop stress risk.")

    if soil_key == "sandy" and temperature >= 34:
        risk_score += 10
        add_factor("Sandy Soil Moisture Loss", "Low rainfall combined with sandy soil may increase moisture loss risk.", "Monitor", 10)
    if soil_key == "clay" and rainfall > 70:
        risk_score += 8
        add_factor("Clay Soil Waterlogging", "Clay soil can retain excess water when rainfall probability is high.", "Monitor", 8)

    if irrigation_key == "canal" and rainfall > 70:
        risk_score += 5
        add_factor("Canal Irrigation Timing", "Canal irrigation should be delayed when rainfall risk is already high.", "Low", 5)
    if irrigation_key == "drip" and moisture_key in ["medium", "good"]:
        risk_score -= 5
        add_factor("Drip Irrigation Support", "Drip irrigation and usable moisture reduce immediate stress risk.", "Low", -5)

    if wind_speed >= 8 and temperature >= 35:
        risk_score += 8
        add_factor("High Wind Exposure", f"Wind speed is {round(wind_speed)} m/s during hot weather, increasing moisture loss.", "Monitor", 8)

    risk_score = max(15, min(100, round(risk_score)))

    if risk_score <= 34:
        risk_level = "Low"
        urgency_level = "Routine Monitoring"
        urgency_display = "Routine Monitoring"
        main_risk_message = "Farm conditions are stable, with only routine monitoring required today."
    elif risk_score <= 64:
        risk_level = "Medium"
        urgency_level = "Attention Needed"
        urgency_display = "Attention Needed"
        main_risk_message = "Moderate farm risk detected. Monitor irrigation, moisture, and weather updates closely."
    else:
        risk_level = "High"
        urgency_level = "Immediate Action Required"
        urgency_display = "Immediate Action Required"
        main_risk_message = "High crop stress risk detected. Immediate moisture and field condition management is needed."

    top_factors = sorted(factors, key=lambda item: item["points"], reverse=True)
    for item in supportive_factors:
        if len(top_factors) >= 4:
            break
        top_factors.append(item)
    top_factors = top_factors[:4]

    while len(top_factors) < 3:
        top_factors.append({
            "title": "Routine Field Watch",
            "reason": "Current values are manageable, but regular field checks help detect changes early.",
            "severity": "Low",
            "points": 0
        })

    if rainfall > 75:
        recommended_mitigation = "Check drainage channels, delay irrigation, and avoid fertilizer application until heavy rainfall risk reduces."
        best_time_to_monitor = "Check field conditions after the next rainfall update."
    elif temperature >= 35 and (humidity <= 35 or moisture_key == "low"):
        recommended_mitigation = "Use evening irrigation and mulching to reduce moisture loss. Increase irrigation frequency slightly if soil remains dry tomorrow."
        best_time_to_monitor = "Monitor again in the evening."
    elif humidity >= 85:
        recommended_mitigation = "Inspect leaves for fungal symptoms, avoid excess irrigation, and keep field airflow clear where possible."
        best_time_to_monitor = "Inspect the crop tomorrow morning."
    elif moisture_key == "low":
        recommended_mitigation = f"Increase monitoring of soil moisture and irrigate with {irrigation} during cooler hours if the field remains dry."
        best_time_to_monitor = "Recheck soil moisture within the next few hours."
    elif rainfall >= 50:
        recommended_mitigation = "Delay irrigation and monitor rainfall before taking further action. Avoid field inputs until wet conditions are clear."
        best_time_to_monitor = "Check field conditions after rainfall update."
    elif risk_level == "Low":
        recommended_mitigation = "Continue routine monitoring and maintain current irrigation schedule. No immediate intervention required."
        best_time_to_monitor = "No urgent check needed before tomorrow morning."
    else:
        recommended_mitigation = "Track the next weather update and adjust irrigation only after checking field moisture."
        best_time_to_monitor = "Monitor again later today."

    reason_summary = (
        f"Temperature is {format_temperature(temperature)}, humidity is {format_percent(humidity)}, "
        f"rainfall probability is {format_percent(rainfall)}, wind speed is {round(wind_speed)} m/s, "
        f"and soil moisture is {moisture_level.lower()} for {crop_name}, which sets the farm at {risk_level.lower()} risk."
    )

    primary_factor = top_factors[0] if top_factors else None
    primary_risk_driver = primary_factor["title"] if primary_factor else "Stable Conditions"
    if risk_level == "Low" and moisture_key == "medium":
        primary_risk_driver = "Moderate Moisture Watch"
        top_concern_summary = "Moderate soil moisture is manageable today, but it should be monitored if temperature or wind increases."
    elif risk_level == "Low":
        primary_risk_driver = "Stable Conditions With Routine Watch"
        top_concern_summary = "Temperature, humidity, rainfall, and soil moisture are currently balanced, so the main need is routine monitoring rather than intervention."
    elif temperature >= 36:
        top_concern_summary = "High temperature is the primary risk driver today and may accelerate moisture loss."
    elif rainfall < 20 and soil_key == "sandy":
        top_concern_summary = "Low rainfall combined with sandy soil may increase moisture loss risk."
    elif moisture_key == "medium":
        top_concern_summary = "Moderate soil moisture may require monitoring if temperature increases."
    elif rainfall > 75:
        top_concern_summary = "High rainfall probability is the main concern because it can increase waterlogging and delay field work."
    elif humidity >= 85:
        top_concern_summary = "High humidity is the main concern because disease pressure can rise in dense crop growth."
    elif primary_factor:
        top_concern_summary = primary_factor["reason"]
    else:
        top_concern_summary = "Current values are stable, but routine checks should continue because field conditions can change quickly."

    if crop and soil_type and irrigation_type and moisture:
        data_confidence = "Data Confidence: High (based on live weather + farm data)"
    elif moisture:
        data_confidence = "Data Confidence: Moderate (limited farm profile data)"
    else:
        data_confidence = "Data Confidence: Moderate (limited moisture data)"

    return {
        "risk_score": risk_score,
        "risk_level": risk_level,
        "main_risk_message": main_risk_message,
        "risk_factors": top_factors,
        "recommended_mitigation": recommended_mitigation,
        "urgency_level": urgency_level,
        "urgency_display": urgency_display,
        "reason_summary": reason_summary,
        "best_time_to_monitor": best_time_to_monitor,
        "primary_risk_driver": primary_risk_driver,
        "top_concern_summary": top_concern_summary,
        "data_confidence": data_confidence
    }


def generate_smart_advisory(crop, soil, temperature, humidity, rainfall, moisture, irrigation_type=None, live_weather=True):
    soil_type = (soil or "").strip().lower()
    crop_name = (crop or "crop").strip()
    moisture_raw = moisture if moisture not in [None, ""] else "Unknown"
    moisture_text = str(moisture_raw).strip().lower()
    irrigation_text = (irrigation_type or "").strip()
    temp_display = format_temperature(temperature)
    humidity_display = format_percent(humidity)
    rainfall_display = format_percent(rainfall)

    moisture_is_low = moisture_text in ["low", "dry", "very low", "below normal"]
    moisture_is_medium = moisture_text in ["medium", "moderate", "normal"]
    moisture_missing = moisture_text in ["unknown", "none", "na", "n/a", ""]
    if moisture_text.replace(".", "", 1).isdigit():
        moisture_value = float(moisture_text)
        moisture_is_low = moisture_value < 35
        moisture_is_medium = 35 <= moisture_value <= 65
        moisture_missing = False

    serious_weather_warning = temperature >= 38 or humidity <= 20 or humidity > 85
    risk_points = 0

    if temperature >= 38:
        risk_points += 3
    elif temperature >= 34:
        risk_points += 2
    elif temperature >= 30:
        risk_points += 1

    if humidity <= 20:
        risk_points += 3
    elif humidity <= 35:
        risk_points += 2
    elif humidity <= 50:
        risk_points += 1

    if rainfall == 0 and temperature >= 34:
        risk_points += 2
    if rainfall < 20 and moisture_is_low:
        risk_points += 2
    if rainfall > 70:
        risk_points += 2
    if moisture_is_low:
        risk_points += 2
    elif moisture_is_medium:
        risk_points += 1
    if soil_type == "sandy" and temperature >= 34:
        risk_points += 1
    if serious_weather_warning:
        risk_points += 2

    if risk_points >= 8:
        priority_level = "High"
    elif risk_points >= 5:
        priority_level = "Medium"
    else:
        priority_level = "Low"

    risky_signals = []
    if temperature >= 34:
        risky_signals.append("high temperature")
    if humidity <= 35:
        risky_signals.append("low humidity")
    if rainfall < 20:
        risky_signals.append("low rainfall chance")
    if moisture_is_low:
        risky_signals.append("low moisture")
    if soil_type == "sandy" and temperature >= 34:
        risky_signals.append("sandy soil in heat")
    if rainfall > 70:
        risky_signals.append("high rainfall chance")
    if humidity > 85:
        risky_signals.append("high humidity")

    irrigation_advice = "No urgent irrigation needed. Continue normal monitoring."
    fertilizer_advice = f"Use balanced fertilizer for {crop_name} based on {soil or 'current'} soil and crop stage."
    weather_warning = "Weather conditions are stable for routine farm work."
    recommended_action = "Inspect the field, check soil moisture, and continue regular crop care today."
    best_time_to_act = "No immediate action required today."
    irrigation_status = "Safe"
    fertilizer_status = "Monitor"
    weather_status = "Safe"

    if rainfall > 70:
        recommended_action = "Delay irrigation and monitor rain conditions before taking field action."
        irrigation_advice = "Do not irrigate today. Rain is likely."
        fertilizer_advice = "Delay fertilizer application until rainfall conditions are clear."
        weather_warning = "High rainfall chance. Field activity may need adjustment."
        best_time_to_act = "Recommended time: Wait until rainfall conditions are clear."
        irrigation_status = "Monitor"
        fertilizer_status = "Monitor"
        weather_status = "Monitor"
        reason_summary = (
            f"Rainfall is {rainfall_display}, temperature is {temp_display}, and humidity is "
            f"{humidity_display}, so irrigation is not advised right now."
        )
    elif temperature >= 34 and humidity <= 35 and rainfall == 0:
        recommended_action = "Use evening irrigation and mulch where possible to reduce moisture loss."
        irrigation_advice = "High evaporation risk. Irrigate in evening."
        fertilizer_advice = "Avoid applying fertilizer during peak heat; apply only after enough moisture is available."
        weather_warning = "Hot and dry conditions may dry soil faster than usual."
        best_time_to_act = "Recommended time: Evening, 6 PM to 7 PM."
        irrigation_status = "Action Needed"
        fertilizer_status = "Monitor"
        weather_status = "Action Needed"
        reason_summary = (
            f"Temperature is {temp_display}, humidity is {humidity_display}, and rainfall is "
            f"{rainfall_display}, so moisture loss risk is high."
        )
    elif moisture_is_low and rainfall < 40:
        recommended_action = "Irrigation is recommended today to avoid crop stress."
        irrigation_advice = f"Irrigate today using {irrigation_text or 'the available irrigation system'} and recheck soil moisture later."
        fertilizer_advice = f"Use balanced fertilizer for {crop_name} only after the crop has enough moisture."
        weather_warning = "Low rainfall and low moisture may stress the crop."
        best_time_to_act = "Recommended time: Evening, 6 PM to 7 PM."
        irrigation_status = "Action Needed"
        fertilizer_status = "Monitor"
        weather_status = "Monitor"
        reason_summary = (
            f"Moisture is {moisture_raw}, rainfall is {rainfall_display}, and temperature is "
            f"{temp_display}, so the crop needs water today."
        )
    elif humidity > 85:
        recommended_action = "Inspect crop leaves for fungal symptoms before applying any input."
        irrigation_advice = "Avoid extra irrigation unless soil is dry."
        fertilizer_advice = "Delay excess nitrogen and inspect leaves before fertilizer application."
        weather_warning = "High humidity may increase fungal disease risk."
        best_time_to_act = "Recommended time: Morning crop inspection."
        irrigation_status = "Monitor"
        fertilizer_status = "Monitor"
        weather_status = "Action Needed"
        reason_summary = (
            f"Humidity is {humidity_display}, temperature is {temp_display}, and rainfall is "
            f"{rainfall_display}, so disease monitoring is important today."
        )
    elif soil_type == "sandy" and temperature >= 34:
        recommended_action = "Apply light irrigation in cooler hours and avoid water wastage."
        irrigation_advice = "Sandy soil loses water fast. Use frequent light irrigation."
        fertilizer_advice = f"Use split fertilizer doses for {crop_name} because sandy soil loses nutrients faster."
        weather_warning = "Warm weather may reduce moisture quickly in sandy soil."
        best_time_to_act = "Recommended time: Early morning or evening."
        irrigation_status = "Action Needed"
        fertilizer_status = "Monitor"
        weather_status = "Monitor"
        reason_summary = (
            f"Soil is sandy, temperature is {temp_display}, and rainfall is {rainfall_display}, "
            "so soil moisture can drop quickly."
        )
    elif rainfall >= 40:
        recommended_action = "Wait for weather change and irrigate only if rain does not occur."
        irrigation_advice = "Delay irrigation for now because rainfall is possible."
        fertilizer_advice = "Apply fertilizer after confirming the field is not too wet."
        weather_warning = "Rainfall is possible. Monitor field condition before activity."
        best_time_to_act = "Recommended time: Monitor conditions in the afternoon."
        irrigation_status = "Monitor"
        fertilizer_status = "Monitor"
        weather_status = "Monitor"
        reason_summary = (
            f"Rainfall is {rainfall_display}, temperature is {temp_display}, and humidity is "
            f"{humidity_display}, so waiting can prevent unnecessary irrigation."
        )
    else:
        reason_summary = (
            f"Temperature is {temp_display}, humidity is {humidity_display}, and rainfall is "
            f"{rainfall_display}, so no urgent field action is required."
        )

    confidence_score = 70
    data_complete = all([crop, soil, not moisture_missing, temperature is not None, humidity is not None, rainfall is not None, irrigation_type])
    clear_weather_signal = bool(risky_signals) or (24 <= temperature <= 32 and 45 <= humidity <= 75 and rainfall < 40)
    same_action_signals = (
        sum([temperature >= 34, humidity <= 35, rainfall < 20, moisture_is_low, soil_type == "sandy" and temperature >= 34]) >= 2
        or rainfall > 70
    )
    mixed_weather_values = (rainfall > 40 and temperature >= 34) or (humidity > 85 and rainfall < 20) or (humidity <= 35 and rainfall > 70)

    if data_complete:
        confidence_score += 5
    if clear_weather_signal:
        confidence_score += 5
    if same_action_signals:
        confidence_score += 5
    if live_weather and any([crop, soil, irrigation_type]):
        confidence_score += 5
    if moisture_missing:
        confidence_score -= 5
    if mixed_weather_values:
        confidence_score -= 5

    confidence_score = max(65, min(95, confidence_score))

    if confidence_score >= 85:
        confidence_level = "high"
    elif confidence_score >= 75:
        confidence_level = "medium"
    else:
        confidence_level = "low"

    return {
        "irrigation_advice": irrigation_advice,
        "fertilizer_advice": fertilizer_advice,
        "weather_warning": weather_warning,
        "recommended_action": recommended_action,
        "priority_level": priority_level,
        "reason_summary": reason_summary,
        "best_time_to_act": best_time_to_act,
        "irrigation_status": irrigation_status,
        "fertilizer_status": fertilizer_status,
        "weather_status": weather_status,
        "confidence_score": confidence_score,
        "confidence_level": confidence_level
    }


def fetch_smart_advisory_farm_data(farmer_id=None):
    mysql_conn = get_mysql_connection()

    if mysql_conn:
        cursor = mysql_conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT farmer_id, name, location FROM farmers")
        except Exception:
            cursor.execute("SELECT farmer_id, name, village AS location FROM farmers")
        farmers = cursor.fetchall()

        selected_farmer_id = farmer_id or (farmers[0]["farmer_id"] if farmers else None)
        try:
            cursor.execute("""
                SELECT
                    f.farmer_id,
                    f.name,
                    f.location,
                    c.crop_name,
                    c.season,
                    l.soil_type,
                    l.land_area,
                    l.irrigation_type,
                    l.moisture_level
                FROM farmers f
                LEFT JOIN crops c ON f.farmer_id = c.farmer_id
                LEFT JOIN lands l ON f.farmer_id = l.farmer_id
                WHERE f.farmer_id = %s
                LIMIT 1
            """, (selected_farmer_id,))
        except Exception:
            try:
                cursor.execute("""
                    SELECT
                        f.farmer_id,
                        f.name,
                        f.village AS location,
                        c.crop_name,
                        c.season,
                        l.soil_type,
                        l.land_area,
                        l.irrigation_type,
                        l.moisture_level
                    FROM farmers f
                    LEFT JOIN crops c ON f.farmer_id = c.farmer_id
                    LEFT JOIN lands l ON f.farmer_id = l.farmer_id
                    WHERE f.farmer_id = %s
                    LIMIT 1
                """, (selected_farmer_id,))
            except Exception:
                cursor.execute("""
                    SELECT
                        f.farmer_id,
                        f.name,
                        f.village AS location,
                        c.crop_name,
                        c.season,
                        l.soil_type,
                        l.land_area,
                        l.irrigation_type
                    FROM farmers f
                    LEFT JOIN crops c ON f.farmer_id = c.farmer_id
                    LEFT JOIN lands l ON f.farmer_id = l.farmer_id
                    WHERE f.farmer_id = %s
                    LIMIT 1
                """, (selected_farmer_id,))
        farm_data = cursor.fetchone()
        if farm_data and not farm_data.get("moisture_level"):
            farm_data["moisture_level"] = "Medium"
        cursor.close()
        mysql_conn.close()
        return farmers, farm_data

    conn = sqlite3.connect('farmer.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT farmer_id, name, village AS location FROM farmers")
    farmers = [dict(row) for row in cursor.fetchall()]
    selected_farmer_id = farmer_id or (farmers[0]["farmer_id"] if farmers else None)

    cursor.execute("""
        SELECT
            f.farmer_id,
            f.name,
            f.village AS location,
            c.crop_name,
            c.season,
            l.soil_type,
            l.land_area,
            l.irrigation_type
        FROM farmers f
        LEFT JOIN crops c ON f.farmer_id = c.farmer_id
        LEFT JOIN lands l ON f.farmer_id = l.farmer_id
        WHERE f.farmer_id = ?
        LIMIT 1
    """, (selected_farmer_id,))
    row = cursor.fetchone()
    farm_data = dict(row) if row else None
    if farm_data:
        farm_data["moisture_level"] = "Medium"

    conn.close()
    return farmers, farm_data


def fetch_risk_prediction_farm_data(farmer_id=None):
    mysql_conn = get_mysql_connection()

    if mysql_conn:
        cursor = mysql_conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT farmer_id, name, location FROM farmers")
        except Exception:
            cursor.execute("SELECT farmer_id, name, village AS location FROM farmers")
        farmers = cursor.fetchall()
        selected_farmer_id = farmer_id or (farmers[0]["farmer_id"] if farmers else None)

        query_variants = [
            """
                SELECT
                    f.farmer_id,
                    f.name,
                    f.location,
                    c.crop_name,
                    c.season,
                    c.crop_status AS crop_stage,
                    c.expected_yield,
                    c.actual_yield,
                    l.soil_type,
                    l.land_area,
                    l.irrigation_type,
                    l.moisture_level
                FROM farmers f
                LEFT JOIN crops c ON f.farmer_id = c.farmer_id
                LEFT JOIN lands l ON f.farmer_id = l.farmer_id
                WHERE f.farmer_id = %s
                LIMIT 1
            """,
            """
                SELECT
                    f.farmer_id,
                    f.name,
                    f.village AS location,
                    c.crop_name,
                    c.season,
                    c.crop_status AS crop_stage,
                    c.expected_yield,
                    c.actual_yield,
                    l.soil_type,
                    l.land_area,
                    l.irrigation_type,
                    l.moisture_level
                FROM farmers f
                LEFT JOIN crops c ON f.farmer_id = c.farmer_id
                LEFT JOIN lands l ON f.farmer_id = l.farmer_id
                WHERE f.farmer_id = %s
                LIMIT 1
            """,
            """
                SELECT
                    f.farmer_id,
                    f.name,
                    f.village AS location,
                    c.crop_name,
                    c.season,
                    l.soil_type,
                    l.land_area,
                    l.irrigation_type
                FROM farmers f
                LEFT JOIN crops c ON f.farmer_id = c.farmer_id
                LEFT JOIN lands l ON f.farmer_id = l.farmer_id
                WHERE f.farmer_id = %s
                LIMIT 1
            """
        ]

        farm_data = None
        for query in query_variants:
            try:
                cursor.execute(query, (selected_farmer_id,))
                farm_data = cursor.fetchone()
                break
            except Exception:
                continue

        if farm_data:
            farm_data.setdefault("moisture_level", "Medium")
            farm_data.setdefault("crop_stage", farm_data.get("crop_status") or "Active")
            farm_data.setdefault("expected_yield", None)
            farm_data.setdefault("actual_yield", None)

        cursor.close()
        mysql_conn.close()
        return farmers, farm_data

    conn = sqlite3.connect('farmer.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT farmer_id, name, village AS location FROM farmers")
    farmers = [dict(row) for row in cursor.fetchall()]
    selected_farmer_id = farmer_id or (farmers[0]["farmer_id"] if farmers else None)

    cursor.execute("""
        SELECT
            f.farmer_id,
            f.name,
            f.village AS location,
            c.crop_name,
            c.season,
            c.crop_status AS crop_stage,
            c.expected_yield,
            c.actual_yield,
            l.soil_type,
            l.land_area,
            l.irrigation_type
        FROM farmers f
        LEFT JOIN crops c ON f.farmer_id = c.farmer_id
        LEFT JOIN lands l ON f.farmer_id = l.farmer_id
        WHERE f.farmer_id = ?
        LIMIT 1
    """, (selected_farmer_id,))
    row = cursor.fetchone()
    farm_data = dict(row) if row else None
    if farm_data:
        farm_data["moisture_level"] = "Medium"

    conn.close()
    return farmers, farm_data


def fetch_stored_weather(location):
    mysql_conn = get_mysql_connection()

    if mysql_conn:
        try:
            cursor = mysql_conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT temperature, humidity, wind_speed, weather_condition
                FROM weather_data
                WHERE city = %s
                ORDER BY weather_id DESC
                LIMIT 1
            """, (location,))
            weather = cursor.fetchone()
            cursor.close()
            mysql_conn.close()
            if weather:
                return {
                    "temperature": weather["temperature"],
                    "humidity": weather["humidity"],
                    "rainfall": 0,
                    "wind_speed": weather.get("wind_speed") or 0,
                    "condition": weather.get("weather_condition") or "Stored weather"
                }
        except Exception:
            mysql_conn.close()

    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()
    cursor.execute("""
        SELECT temperature, humidity, wind_speed, weather_condition
        FROM weather_data
        WHERE city = ?
        ORDER BY weather_id DESC
        LIMIT 1
    """, (location,))
    weather = cursor.fetchone()
    conn.close()

    if not weather:
        return None

    return {
        "temperature": weather[0],
        "humidity": weather[1],
        "rainfall": 0,
        "wind_speed": weather[2] or 0,
        "condition": weather[3] or "Stored weather"
    }


def format_percent(value):
    return f"{round(float(value))}%"


def format_temperature(value):
    return f"{round(float(value))}°C"


def allowed_image_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS


def softmax_scores(score_map):
    labels = list(score_map.keys())
    values = np.array([score_map[label] for label in labels], dtype=np.float64)
    values = values - np.max(values)
    exp_values = np.exp(values)
    probabilities = exp_values / np.sum(exp_values)
    return {
        label: round(float(probability) * 100, 2)
        for label, probability in zip(labels, probabilities)
    }


def load_plant_disease_model():
    global PLANT_DISEASE_MODEL, PLANT_DISEASE_LABELS

    if PLANT_DISEASE_MODEL is not None and PLANT_DISEASE_LABELS is not None:
        return PLANT_DISEASE_MODEL, PLANT_DISEASE_LABELS

    if keras is None or not os.path.exists(PLANT_MODEL_PATH):
        return None, DEFAULT_PLANT_DISEASE_LABELS

    try:
        PLANT_DISEASE_MODEL = keras.models.load_model(PLANT_MODEL_PATH)
        if os.path.exists(PLANT_LABELS_PATH):
            with open(PLANT_LABELS_PATH, "r", encoding="utf-8") as label_file:
                PLANT_DISEASE_LABELS = json.load(label_file)
        else:
            PLANT_DISEASE_LABELS = DEFAULT_PLANT_DISEASE_LABELS
        return PLANT_DISEASE_MODEL, PLANT_DISEASE_LABELS
    except Exception:
        PLANT_DISEASE_MODEL = None
        PLANT_DISEASE_LABELS = DEFAULT_PLANT_DISEASE_LABELS
        return None, DEFAULT_PLANT_DISEASE_LABELS


def prettify_plant_label(raw_label):
    label = (raw_label or "").replace("___", " - ")
    label = label.replace("_", " ")
    label = label.replace("Corn (maize)", "Corn")
    label = label.replace("Pepper, bell", "Bell Pepper")
    label = label.replace("healthy", "Healthy")
    label = " ".join(label.split())
    return label


def normalize_crop_family(crop_name):
    crop_key = (crop_name or "").strip().lower()
    return CROP_ALIASES.get(crop_key)


def disease_family_from_label(label):
    clean = prettify_plant_label(label).lower()

    if "healthy" in clean:
        return "Healthy"
    if "rust" in clean:
        return "Rust"
    if "mildew" in clean:
        return "Powdery Mildew"
    if "blight" in clean or "mold" in clean:
        return "Blight"
    if "spot" in clean or "scab" in clean or "rot" in clean or "mite" in clean or "virus" in clean:
        return "Leaf Spot"
    return "Leaf Spot"


def infer_with_keras_model(image_path, crop_name=None):
    model, labels = load_plant_disease_model()
    if model is None:
        return None

    with Image.open(image_path) as image:
        image = image.convert("RGB").resize(PLANT_MODEL_SIZE)
        arr = np.asarray(image).astype("float32")
        augmented_views = [
            arr,
            np.fliplr(arr),
            np.clip(arr * 1.05, 0, 255),
        ]
        batch = np.stack(augmented_views, axis=0)

    predictions = model.predict(batch, verbose=0)
    predictions = np.asarray(predictions, dtype=np.float64).mean(axis=0)
    predictions = np.asarray(predictions, dtype=np.float64)
    if predictions.ndim != 1 or len(predictions) == 0:
        return None

    if abs(float(predictions.sum()) - 1.0) > 0.05:
        exp_values = np.exp(predictions - np.max(predictions))
        predictions = exp_values / exp_values.sum()

    crop_family = normalize_crop_family(crop_name)
    if crop_family:
        mask = np.array([
            1.0 if raw_label.startswith(crop_family + "___") else 0.0
            for raw_label in labels
        ], dtype=np.float64)
        if mask.sum() > 0:
            filtered = predictions * mask
            if filtered.sum() > 0:
                predictions = filtered / filtered.sum()

    ranked_indices = predictions.argsort()[::-1]
    ranked = []
    for index in ranked_indices[:4]:
        raw_label = labels[index] if index < len(labels) else f"Class {index}"
        ranked.append({
            "raw_label": raw_label,
            "label": prettify_plant_label(raw_label),
            "family": disease_family_from_label(raw_label),
            "confidence": round(float(predictions[index]) * 100, 2)
        })

    top = ranked[0]
    family_label = top["family"]
    if family_label == "Healthy":
        predicted_label = top["label"]
    else:
        predicted_label = top["label"]

    alternatives = [
        {"label": item["label"], "confidence": item["confidence"]}
        for item in ranked[1:4]
    ]

    return {
        "predicted_label": predicted_label,
        "disease_family": family_label,
        "confidence_score": top["confidence"],
        "top_alternative_predictions": alternatives,
        "scan_status": "Completed - TensorFlow plant disease model inference"
    }


def disease_guidance(label, severity_level):
    disease_family = disease_family_from_label(label)
    label_text = prettify_plant_label(label)
    label_lower = label_text.lower()

    if disease_family == "Healthy":
        return {
            "symptoms_summary": "The leaf looks clean and healthy, with no major disease marks visible.",
            "risk_impact": "Current disease risk is low, so crop growth can continue normally if field care remains steady.",
            "cause": "No visible fungal, bacterial, rust, or blight-style damage is apparent in this scan.",
            "recommendation_items": [
                "Continue regular field monitoring once every few days",
                "Maintain balanced irrigation and avoid water stress",
                "Check nearby leaves during the next routine field visit"
            ],
            "treatment_type": "Preventive Monitoring",
            "treatment_mode": "Organic",
            "urgency_note": "No urgent action needed. Continue routine crop care."
        }

    if "late blight" in label_lower:
        symptoms = "Dark wet patches and rapid leaf damage are visible on the leaf."
        risk = "Late blight can spread rapidly across the crop and cause severe yield loss if not controlled early."
        cause = "Late blight infection is commonly driven by cool, wet field conditions and prolonged moisture on leaves."
        chemical = "Apply a suitable fungicide such as Mancozeb or a locally recommended late blight treatment."
        organic = "Remove infected leaves and use neem-based preventive spray only for supportive management."
    elif "early blight" in label_lower:
        symptoms = "Dark brown spots are visible on the leaf surface."
        risk = "Early blight weakens foliage and can reduce plant energy, slowing healthy crop development."
        cause = "Early blight pressure increases in warm conditions when older leaves remain stressed or wet."
        chemical = "Use a recommended protective fungicide and remove badly infected lower leaves."
        organic = "Use neem oil spray as supportive control and keep foliage dry after irrigation."
    elif "scab" in label_lower:
        symptoms = "Dark scab-like patches are visible on the leaf surface."
        risk = "Apple scab can reduce leaf health and increase disease spread through the orchard if unmanaged."
        cause = "Scab usually develops from fungal infection during repeated moisture and poor drying conditions."
        chemical = "Use a suitable orchard fungicide as advised locally and remove heavily affected leaves."
        organic = "Improve orchard sanitation and use preventive organic fungal sprays where available."
    elif "black rot" in label_lower:
        symptoms = "Dark dead patches and damaged leaf tissue are visible in the affected area."
        risk = "Black rot can expand across the crop and weaken plant performance if infected tissue is left in the field."
        cause = "Black rot is usually linked to fungal infection supported by warm, humid crop conditions."
        chemical = "Apply a recommended fungicide and remove infected leaves from the field."
        organic = "Maintain strict field hygiene and use neem-based disease suppression where suitable."
    elif "rust" in label_lower:
        symptoms = "Orange-brown rust spots are visible on the leaf surface or underside."
        risk = "Rust can reduce photosynthesis and quickly weaken crop vigor if lesions continue to spread."
        cause = "Rust spores usually spread under humid conditions and remain active where foliage stays wet."
        chemical = "Use a recommended rust-control fungicide if lesions are increasing across the field."
        organic = "Reduce moisture retention, remove severely affected leaves, and improve field airflow."
    else:
        symptoms = "Visible infected patches are present on the scanned leaf."
        risk = "If disease spread continues, leaf damage may reduce crop growth and final yield quality."
        cause = "The likely cause is pathogen activity supported by moisture stress, dense canopy, or poor airflow."
        chemical = "Use a suitable crop-safe fungicide or bactericide based on local guidance."
        organic = "Use neem oil spray or another approved organic preventive treatment and improve field hygiene."

    if severity_level == "Low":
        recommendation_items = [
            "Remove the most affected leaves and keep monitoring nearby plants",
            "Avoid overhead watering for the next few days",
            organic
        ]
        urgency_note = "Low urgency. Recheck the crop within the next few days."
    elif severity_level == "Medium":
        recommendation_items = [
            "Start treatment on affected plants and monitor spread carefully",
            "Inspect nearby rows and separate badly damaged leaves where possible",
            chemical,
            organic
        ]
        urgency_note = "Action needed soon. Inspect and respond within the next few days."
    else:
        recommendation_items = [
            "Begin treatment immediately on the affected section of the field",
            "Remove heavily infected leaves to reduce disease spread",
            chemical,
            "Inspect surrounding plants within the same day and avoid moisture build-up on foliage"
        ]
        urgency_note = "Action required within 24-48 hours to reduce crop loss."

    return {
        "symptoms_summary": symptoms,
        "risk_impact": risk,
        "cause": cause,
        "recommendation_items": recommendation_items,
        "treatment_type": "Fungicide" if disease_family in ["Blight", "Rust", "Powdery Mildew"] or "rot" in label_lower or "scab" in label_lower else "Disease Control",
        "treatment_mode": "Chemical + Organic",
        "urgency_note": urgency_note
    }


def build_disease_result(predicted_label, confidence_score, alternatives, scan_status, crop_name=None):
    disease_family = disease_family_from_label(predicted_label)
    confidence_score = round(float(confidence_score))
    normalized_crop = normalize_crop_family(crop_name) or (predicted_label.split("___")[0] if "___" in predicted_label else crop_name)
    crop_display = prettify_plant_label(normalized_crop or (crop_name or "Crop"))

    if disease_family == "Healthy":
        severity_level = "Healthy"
        urgency_level = "No Immediate Action"
    elif confidence_score >= 86 or (disease_family == "Blight" and confidence_score >= 72):
        severity_level = "High"
        urgency_level = "Immediate Attention Required"
    elif confidence_score >= 65:
        severity_level = "Medium"
        urgency_level = "Treatment Recommended"
    else:
        severity_level = "Low"
        urgency_level = "Monitor Closely"

    guidance = disease_guidance(predicted_label, severity_level)
    if disease_family == "Healthy":
        diagnosis_message = f"{crop_name or 'The crop'} appears healthy in this scan."
    else:
        diagnosis_message = f"{predicted_label} detected with {confidence_score}% model confidence."

    return {
        "predicted_label": predicted_label,
        "crop_display": crop_display,
        "confidence_score": confidence_score,
        "severity_level": severity_level,
        "urgency_level": urgency_level,
        "symptoms_summary": guidance["symptoms_summary"],
        "risk_impact": guidance["risk_impact"],
        "cause": guidance["cause"],
        "recommendation_items": guidance["recommendation_items"],
        "treatment_type": guidance["treatment_type"],
        "treatment_mode": guidance["treatment_mode"],
        "urgency_note": guidance["urgency_note"],
        "scan_status": scan_status,
        "top_alternative_predictions": alternatives,
        "diagnosis_message": diagnosis_message,
        "analyzed_at": datetime.now().strftime("%d %b %Y, %I:%M %p")
    }


def analyze_crop_image(image_path, crop_name=None):
    model_result = infer_with_keras_model(image_path, crop_name=crop_name)
    if model_result:
        return build_disease_result(
            model_result["predicted_label"],
            model_result["confidence_score"],
            model_result["top_alternative_predictions"],
            model_result["scan_status"],
            crop_name=crop_name
        )

    with Image.open(image_path) as image:
        image = image.convert("RGB")
        image.thumbnail((640, 640))
        arr = np.asarray(image).astype(np.float32) / 255.0

    red = arr[:, :, 0]
    green = arr[:, :, 1]
    blue = arr[:, :, 2]
    brightness = arr.mean(axis=2)
    max_channel = arr.max(axis=2)
    min_channel = arr.min(axis=2)
    saturation = (max_channel - min_channel) / np.maximum(max_channel, 0.01)

    green_mask = (green > red * 1.08) & (green > blue * 1.08) & (green > 0.20)
    yellow_mask = (red > 0.42) & (green > 0.36) & (blue < 0.30) & (np.abs(red - green) < 0.28)
    brown_mask = (red > 0.28) & (green > 0.16) & (green < 0.55) & (blue < 0.28) & (red > blue * 1.25)
    dark_mask = brightness < 0.23
    white_mask = (brightness > 0.72) & (saturation < 0.26)
    rust_mask = (red > 0.45) & (green > 0.16) & (green < 0.46) & (blue < 0.22) & (red > green * 1.18)

    likely_leaf_mask = green_mask | yellow_mask | brown_mask | rust_mask
    leaf_ratio = float(likely_leaf_mask.mean())
    analysis_mask = likely_leaf_mask if leaf_ratio > 0.08 else np.ones(brightness.shape, dtype=bool)

    def masked_ratio(mask):
        return float((mask & analysis_mask).sum() / max(int(analysis_mask.sum()), 1))

    green_ratio = masked_ratio(green_mask)
    yellow_ratio = masked_ratio(yellow_mask)
    brown_ratio = masked_ratio(brown_mask)
    dark_ratio = masked_ratio(dark_mask)
    white_ratio = masked_ratio(white_mask)
    rust_ratio = masked_ratio(rust_mask)

    gray_image = Image.fromarray((brightness * 255).astype(np.uint8))
    edge_image = gray_image.filter(ImageFilter.FIND_EDGES)
    edge_mean = ImageStat.Stat(edge_image).mean[0] / 255.0
    texture_score = float(np.std(brightness[analysis_mask])) if analysis_mask.any() else float(np.std(brightness))
    lesion_signal = min(1.0, brown_ratio + dark_ratio + rust_ratio + (texture_score * 0.55) + (edge_mean * 0.35))

    score_map = {
        "Healthy": 1.55 + green_ratio * 2.4 - lesion_signal * 1.55 - white_ratio * 1.1 - rust_ratio * 1.25,
        "Leaf Spot": 0.85 + brown_ratio * 2.2 + dark_ratio * 1.35 + texture_score * 1.4 + edge_mean * 0.85 - white_ratio * 0.45,
        "Blight": 0.75 + yellow_ratio * 1.35 + brown_ratio * 1.8 + dark_ratio * 1.6 + (1 - green_ratio) * 0.75,
        "Powdery Mildew": 0.55 + white_ratio * 3.2 + (1 - saturation.mean()) * 0.55 - rust_ratio * 0.55,
        "Rust": 0.55 + rust_ratio * 3.3 + brown_ratio * 0.75 + yellow_ratio * 0.45 - white_ratio * 0.35
    }

    if leaf_ratio < 0.08:
        score_map["Healthy"] -= 0.35
        score_map["Leaf Spot"] += 0.2
        scan_status = "Completed - fallback visual analysis, limited leaf area detected"
    else:
        scan_status = "Completed - fallback visual analysis, model file not found"

    probabilities = softmax_scores(score_map)
    ranked = sorted(probabilities.items(), key=lambda item: item[1], reverse=True)
    predicted_label = ranked[0][0]
    confidence_score = ranked[0][1]
    alternatives = [
        {"label": label, "confidence": confidence}
        for label, confidence in ranked[1:4]
    ]

    return build_disease_result(predicted_label, confidence_score, alternatives, scan_status, crop_name=crop_name)


def ensure_disease_scan_table():
    mysql_conn = get_mysql_connection()
    if mysql_conn:
        cursor = mysql_conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS disease_scan_logs (
                scan_id INT AUTO_INCREMENT PRIMARY KEY,
                farmer_id INT NULL,
                crop_name VARCHAR(120),
                image_path VARCHAR(255),
                predicted_label VARCHAR(120),
                confidence_score FLOAT,
                severity_level VARCHAR(60),
                urgency_level VARCHAR(120),
                analyzed_at DATETIME
            )
        """)
        mysql_conn.commit()
        cursor.close()
        mysql_conn.close()
        return

    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS disease_scan_logs (
            scan_id INTEGER PRIMARY KEY AUTOINCREMENT,
            farmer_id INTEGER,
            crop_name TEXT,
            image_path TEXT,
            predicted_label TEXT,
            confidence_score REAL,
            severity_level TEXT,
            urgency_level TEXT,
            analyzed_at TEXT
        )
    """)
    conn.commit()
    conn.close()


def fetch_disease_farmers():
    mysql_conn = get_mysql_connection()
    if mysql_conn:
        cursor = mysql_conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT farmer_id, name, location FROM farmers")
        except Exception:
            cursor.execute("SELECT farmer_id, name, village AS location FROM farmers")
        farmers = cursor.fetchall()
        cursor.close()
        mysql_conn.close()
        return farmers

    conn = sqlite3.connect('farmer.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT farmer_id, name, village AS location FROM farmers")
    farmers = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return farmers


def fetch_farmer_crop_name(farmer_id):
    if not farmer_id:
        return None

    mysql_conn = get_mysql_connection()
    if mysql_conn:
        cursor = mysql_conn.cursor()
        try:
            cursor.execute("SELECT crop_name FROM crops WHERE farmer_id = %s ORDER BY crop_id DESC LIMIT 1", (farmer_id,))
            row = cursor.fetchone()
        except Exception:
            row = None
        cursor.close()
        mysql_conn.close()
        return row[0] if row else None

    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()
    cursor.execute("SELECT crop_name FROM crops WHERE farmer_id = ? ORDER BY crop_id DESC LIMIT 1", (farmer_id,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


def save_disease_scan_log(farmer_id, crop_name, image_path, result):
    ensure_disease_scan_table()
    analyzed_at_db = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mysql_conn = get_mysql_connection()

    if mysql_conn:
        cursor = mysql_conn.cursor()
        cursor.execute("""
            INSERT INTO disease_scan_logs
            (farmer_id, crop_name, image_path, predicted_label, confidence_score, severity_level, urgency_level, analyzed_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            farmer_id,
            crop_name,
            image_path,
            result["predicted_label"],
            result["confidence_score"],
            result["severity_level"],
            result["urgency_level"],
            analyzed_at_db
        ))
        mysql_conn.commit()
        cursor.close()
        mysql_conn.close()
        return

    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO disease_scan_logs
        (farmer_id, crop_name, image_path, predicted_label, confidence_score, severity_level, urgency_level, analyzed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        farmer_id,
        crop_name,
        image_path,
        result["predicted_label"],
        result["confidence_score"],
        result["severity_level"],
        result["urgency_level"],
        analyzed_at_db
    ))
    conn.commit()
    conn.close()


def fetch_disease_scan_history(farmer_id=None, limit=5):
    ensure_disease_scan_table()
    mysql_conn = get_mysql_connection()

    if mysql_conn:
        cursor = mysql_conn.cursor(dictionary=True)
        if farmer_id:
            cursor.execute("""
                SELECT crop_name, predicted_label, confidence_score, severity_level, urgency_level, analyzed_at
                FROM disease_scan_logs
                WHERE farmer_id = %s
                ORDER BY analyzed_at DESC
                LIMIT %s
            """, (farmer_id, limit))
        else:
            cursor.execute("""
                SELECT crop_name, predicted_label, confidence_score, severity_level, urgency_level, analyzed_at
                FROM disease_scan_logs
                ORDER BY analyzed_at DESC
                LIMIT %s
            """, (limit,))
        rows = cursor.fetchall()
        cursor.close()
        mysql_conn.close()
        return rows

    conn = sqlite3.connect('farmer.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    if farmer_id:
        cursor.execute("""
            SELECT crop_name, predicted_label, confidence_score, severity_level, urgency_level, analyzed_at
            FROM disease_scan_logs
            WHERE farmer_id = ?
            ORDER BY analyzed_at DESC
            LIMIT ?
        """, (farmer_id, limit))
    else:
        cursor.execute("""
            SELECT crop_name, predicted_label, confidence_score, severity_level, urgency_level, analyzed_at
            FROM disease_scan_logs
            ORDER BY analyzed_at DESC
            LIMIT ?
        """, (limit,))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

# Home Page
@app.route('/health')
def health():
    return jsonify({"status": "healthy"})


@app.route('/runtime-uploads/<path:filename>')
def runtime_upload(filename):
    return send_from_directory(DISEASE_UPLOAD_FOLDER, filename)


@app.route('/api/current-weather')
def current_weather_api():
    city = request.args.get('city', '').strip()
    if not city:
        return jsonify({"error": "City is required"}), 400

    weather = fetch_weather_api(city)
    if not weather:
        return jsonify({"error": "Live weather is currently unavailable"}), 503

    return jsonify({
        "temperature": weather["temperature"],
        "humidity": weather["humidity"],
        "wind_speed": weather.get("wind_speed") or 0,
        "condition": weather.get("condition") or "Current weather"
    })


@app.route('/')
def home():
    return redirect(url_for('login'))


# =========================
# NEW AI CROP RECOMMENDATION FORM FEATURE
# =========================
@app.route('/crop-recommendation')
def crop_recommendation():
    return render_template('crop_recommendation.html')


@app.route('/get-crop-recommendation-ai', methods=['POST'])
def get_crop_recommendation_ai():
    soil_type = request.form['soil_type']
    season = request.form['season']
    water_availability = request.form['water_availability']
    land_size = float(request.form['land_size'])
    budget = float(request.form['budget'])

    conn = sqlite3.connect('farmer.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM crop_recommendation_rules")
    all_crops = cursor.fetchall()
    conn.close()

    recommendations = []

    for crop in all_crops:
        score = 0
        reasons = []

        # Soil match = 30
        if crop["soil_type"].lower() == soil_type.lower():
            score += 30
            reasons.append("Soil type matched")

        # Season match = 25
        if crop["season"].lower() == season.lower():
            score += 25
            reasons.append("Season matched")

        # Water match = 20
        if crop["water_availability"].lower() == water_availability.lower():
            score += 20
            reasons.append("Water availability matched")

        # Land size match = 15
        if crop["min_land_size"] <= land_size <= crop["max_land_size"]:
            score += 15
            reasons.append("Land size suitable")

        # Budget match = 10
        if crop["min_budget"] <= budget <= crop["max_budget"]:
            score += 10
            reasons.append("Budget suitable")

        # Recommendation type + color class
        if score >= 80:
            recommendation_type = "Best Match"
            badge_class = "badge-best"
            score_class = "score-best"
        elif score >= 60:
            recommendation_type = "Good Option"
            badge_class = "badge-good"
            score_class = "score-good"
        else:
            recommendation_type = "Risky Option"
            badge_class = "badge-risky"
            score_class = "score-risky"

        recommendations.append({
            "crop_name": crop["crop_name"],
            "score": score,
            "profit_level": crop["profit_level"],
            "risk_level": crop["risk_level"],
            "reason": crop["recommendation_reason"],
            "matched_reasons": reasons,
            "recommendation_type": recommendation_type,
            "badge_class": badge_class,
            "score_class": score_class
        })

    recommendations = sorted(recommendations, key=lambda x: x["score"], reverse=True)
    top_recommendations = recommendations[:3]

    best_crop = top_recommendations[0] if top_recommendations else None
    second_crop = top_recommendations[1] if len(top_recommendations) > 1 else None

    comparison_insight = ""
    if best_crop and second_crop:
        score_diff = best_crop["score"] - second_crop["score"]
        comparison_insight = (
            f"{best_crop['crop_name']} ranks above {second_crop['crop_name']} "
            f"by {score_diff} points based on better overall farm suitability."
        )

    return render_template(
        'recommendation_result.html',
        recommendations=top_recommendations,
        best_crop=best_crop,
        comparison_insight=comparison_insight,
        user_input={
            "soil_type": soil_type,
            "season": season,
            "water_availability": water_availability,
            "land_size": land_size,
            "budget": budget
        }
    )

# Login Page
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect('farmer.db')
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE email=? AND password=?", (email, password))
        user = cursor.fetchone()

        conn.close()

        if user:
            return redirect(url_for('dashboard'))
        else:
            return "Invalid Email or Password ❌"

    return render_template("login.html")


# Signup Page
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect('farmer.db')
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
            (name, email, password)
        )

        conn.commit()
        conn.close()

        return redirect(url_for('login'))

    return render_template("signup.html")


# OTP Verification
@app.route('/verify', methods=['GET', 'POST'])
def verify():
    if request.method == 'POST':
        otp = request.form['otp']
        print("OTP Entered:", otp)
        return redirect(url_for('dashboard'))

    return render_template("verify.html")


# Dashboard
@app.route('/dashboard')
def dashboard():
    return render_template("dashboard.html")


@app.route('/admin')
def admin_panel():
    admin_data = fetch_admin_panel_data()
    return render_template(
        "admin_panel.html",
        overview=admin_data["overview"],
        farmers=admin_data["farmers"],
        priority_farmers=admin_data["priority_farmers"],
        insights=admin_data["insights"],
        crop_distribution=admin_data["crop_distribution"],
        soil_distribution=admin_data["soil_distribution"],
        irrigation_breakdown=admin_data["irrigation_breakdown"],
        season_distribution=admin_data["season_distribution"],
        irrigation_productivity=admin_data["irrigation_productivity"],
        disease_summary=admin_data["disease_summary"],
        climate_summary=admin_data["climate_summary"],
        chart_data={
            "crop_distribution": admin_data["crop_distribution"],
            "soil_distribution": admin_data["soil_distribution"],
            "season_distribution": admin_data["season_distribution"],
            "irrigation_productivity": admin_data["irrigation_productivity"]
        }
    )


@app.route('/smart_advisory')
def smart_advisory():
    farmer_id = request.args.get("farmer_id", type=int)
    farmers, farm_data = fetch_smart_advisory_farm_data(farmer_id)

    if not farm_data:
        return render_template(
            "smart_advisory.html",
            farmers=farmers,
            selected_farmer_id=farmer_id,
            error="No farmer, crop, or land data found for Smart Advisory."
        )

    location = farm_data.get("location") or "Pune"
    live_weather = fetch_weather_api(location)
    stored_weather = None if live_weather else fetch_stored_weather(location)
    weather = live_weather or stored_weather

    if live_weather:
        system_status = "System Active | Real-time data connected"
    elif stored_weather:
        system_status = "System Active | Database fallback connected"
    else:
        system_status = "System Active | Estimated advisory mode"

    if not weather:
        weather = {
            "temperature": 30,
            "humidity": 60,
            "rainfall": 0,
            "wind_speed": 0,
            "condition": "Estimated clear conditions"
        }

    moisture = normalize_moisture_value(farm_data.get("moisture_level") or "Medium")
    farm_data["moisture_level"] = moisture

    advisory = generate_smart_advisory(
        farm_data.get("crop_name"),
        farm_data.get("soil_type"),
        float(weather["temperature"]),
        float(weather["humidity"]),
        float(weather["rainfall"]),
        moisture,
        farm_data.get("irrigation_type")
    )

    return render_template(
        "smart_advisory.html",
        farmers=farmers,
        selected_farmer_id=farm_data.get("farmer_id"),
        farmer=farm_data,
        weather_display={
            "temperature": format_temperature(weather["temperature"]),
            "humidity": format_percent(weather["humidity"]),
            "rainfall": format_percent(weather["rainfall"])
        },
        advisory=advisory,
        last_updated=datetime.now().strftime("%d %b %Y, %I:%M %p"),
        system_status=system_status,
        error=None
    )


@app.route('/risk_prediction')
def risk_prediction():
    farmer_id = request.args.get("farmer_id", type=int)
    farmers, farm_data = fetch_risk_prediction_farm_data(farmer_id)

    if not farm_data:
        return render_template(
            "risk_prediction.html",
            farmers=farmers,
            selected_farmer_id=farmer_id,
            error="No farmer, crop, or land data found for Risk Prediction."
        )

    location = farm_data.get("location") or "Pune"
    live_weather = fetch_weather_api(location)
    stored_weather = None if live_weather else fetch_stored_weather(location)
    weather = live_weather or stored_weather

    if live_weather:
        system_status = "System Active | Real-time data connected"
    elif stored_weather:
        system_status = "System Active | Database fallback connected"
    else:
        system_status = "System Active | Estimated risk mode"

    if not weather:
        weather = {
            "temperature": 30,
            "humidity": 60,
            "rainfall": 0,
            "wind_speed": 0,
            "condition": "Estimated clear conditions"
        }

    moisture = normalize_moisture_value(farm_data.get("moisture_level") or "Medium")
    farm_data["moisture_level"] = moisture

    risk = generate_risk_prediction(
        farm_data.get("crop_name"),
        farm_data.get("soil_type"),
        moisture,
        farm_data.get("irrigation_type"),
        float(weather["temperature"]),
        float(weather["humidity"]),
        float(weather["rainfall"]),
        float(weather.get("wind_speed") or 0)
    )

    previous_pattern = "No previous loss pattern found."
    expected_yield = farm_data.get("expected_yield")
    actual_yield = farm_data.get("actual_yield")
    if expected_yield and actual_yield:
        try:
            yield_gap = float(expected_yield) - float(actual_yield)
            if yield_gap > 0:
                previous_pattern = f"Previous yield was {round(yield_gap, 2)} units below expectation."
            else:
                previous_pattern = "Previous yield met or exceeded expectation."
        except (TypeError, ValueError):
            previous_pattern = "Previous yield values are available but not comparable."

    return render_template(
        "risk_prediction.html",
        farmers=farmers,
        selected_farmer_id=farm_data.get("farmer_id"),
        farmer=farm_data,
        weather=weather,
        weather_display={
            "temperature": format_temperature(weather["temperature"]),
            "humidity": format_percent(weather["humidity"]),
            "rainfall": format_percent(weather["rainfall"]),
            "wind_speed": f"{round(float(weather.get('wind_speed') or 0))} m/s",
            "condition": str(weather.get("condition") or "Current weather").title()
        },
        risk=risk,
        previous_pattern=previous_pattern,
        last_updated=datetime.now().strftime("%d %b %Y, %I:%M %p"),
        system_status=system_status,
        error=None
    )


@app.route('/risk-prediction')
def risk_prediction_alias():
    return redirect(url_for('risk_prediction'))


@app.route('/disease_detection', methods=['GET', 'POST'])
def disease_detection():
    os.makedirs(DISEASE_UPLOAD_FOLDER, exist_ok=True)
    farmers = fetch_disease_farmers()
    selected_farmer_id = request.form.get("farmer_id", type=int) or request.args.get("farmer_id", type=int)
    result = None
    image_url = None
    crop_name = request.form.get("crop_name") or fetch_farmer_crop_name(selected_farmer_id) or ""
    error = None

    if request.method == "POST":
        uploaded_file = request.files.get("crop_image")
        if not uploaded_file or uploaded_file.filename == "":
            error = "Please upload a clear crop leaf image before analysis."
        elif not crop_name:
            error = "Please select the crop name before detection for accurate disease analysis."
        elif not allowed_image_file(uploaded_file.filename):
            error = "Unsupported file type. Please upload PNG, JPG, JPEG, or WEBP image."
        else:
            safe_name = secure_filename(uploaded_file.filename)
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
            stored_filename = f"{timestamp}_{safe_name}"
            image_path = os.path.join(DISEASE_UPLOAD_FOLDER, stored_filename)
            uploaded_file.save(image_path)

            try:
                result = analyze_crop_image(image_path, crop_name=crop_name)
                relative_path = os.path.join("uploads", "disease_scans", stored_filename).replace("\\", "/")
                image_url = url_for("runtime_upload", filename=stored_filename)
                save_disease_scan_log(selected_farmer_id, crop_name, relative_path, result)
            except Exception:
                error = "Image analysis failed. Please upload a clearer leaf image and try again."

    history = fetch_disease_scan_history(selected_farmer_id, limit=5)
    model_available = keras is not None and os.path.exists(PLANT_MODEL_PATH)
    model_status = (
        "TensorFlow model active"
        if model_available
        else "TensorFlow ready | Train model to replace fallback analysis"
    )

    return render_template(
        "disease_detection.html",
        farmers=farmers,
        selected_farmer_id=selected_farmer_id,
        crop_name=crop_name,
        crop_options=CROP_OPTIONS,
        result=result,
        image_url=image_url,
        history=history,
        error=error,
        system_status="System Active | Image analysis ready",
        model_status=model_status,
        model_available=model_available
    )


@app.route('/disease-detection')
def disease_detection_alias():
    return redirect(url_for('disease_detection'))


# About Page
@app.route('/about')
def about():
    return redirect(url_for('dashboard'))


# Features Page
@app.route('/features')
def features():
    return redirect(url_for('dashboard'))


# Weather Page
@app.route('/weather')
def weather():
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT farmer_id, name, village FROM farmers")
    farmers = cursor.fetchall()

    conn.close()

    return render_template("weather.html", farmers=farmers)


@app.route('/get_weather/<int:farmer_id>')
def get_weather(farmer_id):
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT name, village FROM farmers WHERE farmer_id = ?", (farmer_id,))
    farmer = cursor.fetchone()

    if not farmer:
        conn.close()
        return {"error": "Farmer not found"}

    farmer_name = farmer[0]
    city = farmer[1]

    cursor.execute("""
        SELECT temperature, humidity, wind_speed, weather_condition, record_date
        FROM weather_data
        WHERE city = ?
        ORDER BY weather_id DESC
        LIMIT 1
    """, (city,))
    weather = cursor.fetchone()

    conn.close()

    if not weather:
        return {"error": "Weather data not found"}

    return {
        "farmer_name": farmer_name,
        "city": city,
        "temperature": weather[0],
        "humidity": weather[1],
        "wind_speed": weather[2],
        "weather_condition": weather[3],
        "record_date": weather[4]
    }


# Crop Advisory Page
@app.route('/crop')
def crop():
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT farmer_id, name, village FROM farmers")
    farmers = cursor.fetchall()

    conn.close()

    return render_template('crop.html', farmers=farmers)


@app.route('/get_crop_recommendation/<int:farmer_id>')
def get_crop_recommendation_by_farmer(farmer_id):
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT name, village FROM farmers WHERE farmer_id = ?", (farmer_id,))
    farmer = cursor.fetchone()

    if not farmer:
        conn.close()
        return {"error": "Farmer not found"}

    farmer_name = farmer[0]
    city = farmer[1]

    cursor.execute("""
        SELECT soil_type, land_area
        FROM lands
        WHERE farmer_id = ?
        LIMIT 1
    """, (farmer_id,))
    land = cursor.fetchone()

    cursor.execute("""
        SELECT season
        FROM crops
        WHERE farmer_id = ?
        LIMIT 1
    """, (farmer_id,))
    crop_data = cursor.fetchone()

    cursor.execute("""
        SELECT temperature, humidity, weather_condition
        FROM weather_data
        WHERE city = ?
        ORDER BY weather_id DESC
        LIMIT 1
    """, (city,))
    weather = cursor.fetchone()

    conn.close()

    if not land or not crop_data or not weather:
        return {"error": "Required data not found for this farmer"}

    soil_type = land[0]
    land_area = land[1]
    season = crop_data[0]
    temperature = weather[0]
    humidity = weather[1]
    weather_condition = weather[2]

    recommended_crop = ""
    reason = ""
    advisory = ""

    if soil_type == "Clay" and season == "Kharif" and 20 <= temperature <= 32:
        recommended_crop = "Rice 🌾"
        reason = "Clay soil retains water well and current Kharif weather is suitable for rice."
        advisory = "Maintain water balance and monitor fungal disease if humidity increases."
    elif soil_type == "Loamy" and season == "Rabi" and 15 <= temperature <= 26:
        recommended_crop = "Wheat 🌾"
        reason = "Loamy soil and moderate winter conditions are ideal for wheat cultivation."
        advisory = "Use balanced fertilizer and irrigate during key growth stages."
    elif soil_type == "Sandy" and season == "Kharif" and 25 <= temperature <= 35:
        recommended_crop = "Maize 🌽"
        reason = "Sandy soil with warm climate supports maize with proper irrigation."
        advisory = "Use nitrogen-rich fertilizer and irrigate during tasseling stage."
    elif soil_type == "Sandy" and season == "Zaid":
        recommended_crop = "Millet 🌾"
        reason = "Millet is heat tolerant and suitable for drier sandy soil conditions."
        advisory = "Prefer light irrigation and moisture conservation methods."
    elif soil_type == "Loamy":
        recommended_crop = "Sugarcane 🌿"
        reason = "Loamy soil supports deeper root development and good nutrient balance."
        advisory = "Ensure regular irrigation and organic nutrient support."
    else:
        recommended_crop = "Vegetables 🥬"
        reason = "Current conditions are better suited for flexible short-duration crops."
        advisory = "Choose market-demand vegetables and manage irrigation carefully."

    return {
        "farmer_name": farmer_name,
        "city": city,
        "soil_type": soil_type,
        "land_area": land_area,
        "season": season,
        "temperature": temperature,
        "humidity": humidity,
        "weather_condition": weather_condition,
        "recommended_crop": recommended_crop,
        "reason": reason,
        "advisory": advisory
    }


# AI Page
@app.route('/ai')
def ai():
    return render_template("ai.html")


# AI Crop Prediction
@app.route('/predict', methods=['POST'])
def predict():
    soil = request.form['soil']
    temp = int(request.form['temp'])
    rain = int(request.form['rain'])

    if soil == "Loamy" and 20 <= temp <= 30 and rain > 50:
        crop = "🌾 Recommended Crop: Rice"
    elif soil == "Loamy" and 15 <= temp <= 25:
        crop = "🌾 Recommended Crop: Wheat"
    elif soil == "Sandy" and 25 <= temp <= 35:
        crop = "🌽 Recommended Crop: Maize"
    elif soil == "Clay" and rain > 70:
        crop = "🍚 Recommended Crop: Rice"
    elif soil == "Sandy" and temp > 30:
        crop = "🌾 Recommended Crop: Millet (Bajra)"
    elif soil == "Loamy" and 20 <= temp <= 35:
        crop = "🌿 Recommended Crop: Sugarcane"
    elif soil == "Sandy" and 25 <= temp <= 35 and rain < 60:
        crop = "🥜 Recommended Crop: Groundnut"
    elif soil == "Clay" and 20 <= temp <= 30:
        crop = "🌱 Recommended Crop: Soybean"
    elif soil == "Loamy" and 18 <= temp <= 28:
        crop = "🌾 Recommended Crop: Barley"
    elif soil == "Sandy" and 22 <= temp <= 32:
        crop = "🌶 Recommended Crop: Cotton"
    else:
        crop = "🥬 Recommended Crop: Vegetables (Tomato, Onion, Potato)"

    return render_template("result.html", crop=crop)


# Logout
@app.route('/logout')
def logout():
    return redirect(url_for('login'))


@app.route('/market')
def market():
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT farmer_id, name, village FROM farmers")
    farmers = cursor.fetchall()

    conn.close()

    return render_template('market.html', farmers=farmers)


@app.route('/get_market/<int:farmer_id>')
def get_market(farmer_id):
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM farmers WHERE farmer_id = ?", (farmer_id,))
    farmer = cursor.fetchone()

    if not farmer:
        conn.close()
        return {"error": "Farmer not found"}

    farmer_name = farmer[0]

    cursor.execute("""
        SELECT crop_name
        FROM crops
        WHERE farmer_id = ?
        LIMIT 1
    """, (farmer_id,))
    crop_data = cursor.fetchone()

    if not crop_data:
        conn.close()
        return {"error": "Crop data not found"}

    crop_name = crop_data[0]

    cursor.execute("""
        SELECT market_name, price, trend, advice, record_date
        FROM market_prices
        WHERE crop_name = ?
        ORDER BY price_id DESC
        LIMIT 1
    """, (crop_name,))
    market = cursor.fetchone()

    conn.close()

    if not market:
        return {"error": "Market data not found"}

    market_name = market[0]
    price = market[1]
    trend = market[2]
    advice = market[3]
    record_date = market[4]

    recommendation = ""

    if trend.lower() == "rising":
        recommendation = "✅ Market trend is rising. This is generally a good time to sell."
    elif trend.lower() == "stable":
        recommendation = "ℹ️ Market trend is stable. You may sell normally or hold briefly if needed."
    elif trend.lower() == "falling":
        recommendation = "⚠️ Market trend is falling. Holding stock for some time may help if possible."
    else:
        recommendation = "📌 Check local mandi daily for best selling decision."

    return {
        "farmer_name": farmer_name,
        "crop_name": crop_name,
        "market_name": market_name,
        "price": price,
        "trend": trend,
        "advice": advice,
        "record_date": record_date,
        "recommendation": recommendation
    }


@app.route('/productivity')
def productivity():
    return render_template('productivity.html')


@app.route('/soil')
def soil():
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT farmer_id, name, village FROM farmers")
    farmers = cursor.fetchall()

    conn.close()

    return render_template('soil.html', farmers=farmers)


@app.route('/get_soil/<int:farmer_id>')
def get_soil(farmer_id):
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM farmers WHERE farmer_id = ?", (farmer_id,))
    farmer = cursor.fetchone()

    if not farmer:
        conn.close()
        return {"error": "Farmer not found"}

    farmer_name = farmer[0]

    cursor.execute("""
        SELECT land_area, soil_type, ph_value, nitrogen, phosphorus, potassium, irrigation_type
        FROM lands
        WHERE farmer_id = ?
        LIMIT 1
    """, (farmer_id,))
    soil = cursor.fetchone()

    conn.close()

    if not soil:
        return {"error": "Soil data not found"}

    return {
        "farmer_name": farmer_name,
        "land_area": soil[0],
        "soil_type": soil[1],
        "ph_value": soil[2],
        "nitrogen": soil[3],
        "phosphorus": soil[4],
        "potassium": soil[5],
        "irrigation_type": soil[6]
    }


@app.route('/calendar')
def calendar():
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT farmer_id, name, village FROM farmers")
    farmers = cursor.fetchall()

    conn.close()

    return render_template('calendar.html', farmers=farmers)


@app.route('/get_calendar/<int:farmer_id>')
def get_calendar(farmer_id):
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM farmers WHERE farmer_id = ?", (farmer_id,))
    farmer = cursor.fetchone()

    if not farmer:
        conn.close()
        return {"error": "Farmer not found"}

    farmer_name = farmer[0]

    cursor.execute("""
        SELECT crop_name, season, sowing_date, crop_status
        FROM crops
        WHERE farmer_id = ?
        LIMIT 1
    """, (farmer_id,))
    crop = cursor.fetchone()

    conn.close()

    if not crop:
        return {"error": "Crop data not found"}

    crop_name = crop[0]
    season = crop[1]
    sowing_date = crop[2]
    crop_status = crop[3]

    irrigation = ""
    fertilizer = ""
    harvest = ""
    tips = ""

    if crop_name.lower() == "rice":
        irrigation = "Keep field moist regularly, especially during early growth."
        fertilizer = "Apply nitrogen in split doses during vegetative stage."
        harvest = "October to November"
        tips = "Ensure proper water management and monitor pest attacks."
    elif crop_name.lower() == "wheat":
        irrigation = "Irrigate at crown root initiation, flowering, and grain filling stages."
        fertilizer = "Apply nitrogen and phosphorus before sowing and top dress later."
        harvest = "March to April"
        tips = "Avoid over-irrigation and use certified seeds."
    elif crop_name.lower() == "maize":
        irrigation = "Water at knee-high, tasseling, and grain filling stages."
        fertilizer = "Use balanced NPK fertilizer with nitrogen top dressing."
        harvest = "September to October"
        tips = "Good drainage is important for maize growth."
    elif crop_name.lower() == "cotton":
        irrigation = "Moderate irrigation at flowering and boll formation stages."
        fertilizer = "Apply potash and nitrogen in recommended quantity."
        harvest = "October to January"
        tips = "Monitor bollworm and keep weed growth controlled."
    elif crop_name.lower() == "sugarcane":
        irrigation = "Frequent irrigation is needed in summer months."
        fertilizer = "Apply nitrogen in multiple stages and add organic manure."
        harvest = "10 to 12 months after planting"
        tips = "Keep row spacing proper and control ratoon management."
    elif crop_name.lower() == "groundnut":
        irrigation = "Irrigate during flowering and pod formation."
        fertilizer = "Use gypsum and phosphorus for better pod development."
        harvest = "September to October"
        tips = "Avoid waterlogging and use loose soil for better pods."
    elif crop_name.lower() == "soybean":
        irrigation = "Usually rainfed, but light irrigation may be needed in dry spells."
        fertilizer = "Apply phosphorus-rich fertilizer before sowing."
        harvest = "September to October"
        tips = "Use disease-resistant varieties and ensure proper drainage."
    elif crop_name.lower() == "barley":
        irrigation = "Provide irrigation at early growth and grain development stages."
        fertilizer = "Apply nitrogen and organic manure in balanced amount."
        harvest = "March to April"
        tips = "Barley grows better in cool and dry climate."
    elif crop_name.lower() == "millet":
        irrigation = "Light irrigation is enough in dry conditions."
        fertilizer = "Use organic manure and moderate nitrogen."
        harvest = "August to September"
        tips = "Millet is drought tolerant and suitable for low water regions."
    else:
        irrigation = "Use crop-specific irrigation based on season and soil."
        fertilizer = "Apply balanced fertilizer after checking soil condition."
        harvest = "Depends on crop type and season"
        tips = "Follow seasonal farming schedule carefully."

    return {
        "farmer_name": farmer_name,
        "crop_name": crop_name,
        "season": season,
        "sowing_date": sowing_date,
        "crop_status": crop_status,
        "irrigation": irrigation,
        "fertilizer": fertilizer,
        "harvest": harvest,
        "tips": tips
    }


@app.route('/analytics')
def analytics():
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT farmer_id, name, village FROM farmers")
    farmers = cursor.fetchall()

    conn.close()

    return render_template('analytics.html', farmers=farmers)


@app.route('/get_analytics/<int:farmer_id>')
def get_analytics(farmer_id):
    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM farmers WHERE farmer_id = ?", (farmer_id,))
    farmer = cursor.fetchone()

    if not farmer:
        conn.close()
        return {"error": "Farmer not found"}

    farmer_name = farmer[0]

    cursor.execute("""
        SELECT crop_id, crop_name, expected_yield, actual_yield
        FROM crops
        WHERE farmer_id = ?
        LIMIT 1
    """, (farmer_id,))
    crop = cursor.fetchone()

    cursor.execute("""
        SELECT expense, income, productivity, profit, report_date
        FROM analytics
        WHERE farmer_id = ?
        LIMIT 1
    """, (farmer_id,))
    analytics_data = cursor.fetchone()

    cursor.execute("""
        SELECT land_area
        FROM lands
        WHERE farmer_id = ?
        LIMIT 1
    """, (farmer_id,))
    land = cursor.fetchone()

    conn.close()

    if not crop or not analytics_data or not land:
        return {"error": "Analytics data not found"}

    crop_name = crop[1]
    expected_yield = crop[2]
    actual_yield = crop[3]

    expense = analytics_data[0]
    income = analytics_data[1]
    productivity = analytics_data[2]
    profit = analytics_data[3]
    report_date = analytics_data[4]

    land_area = land[0]
    yield_per_acre = round(actual_yield / land_area, 2) if land_area > 0 else 0

    if profit < 0:
        status = "Loss ❌"
    else:
        status = "Profit ✅"

    return {
        "farmer_name": farmer_name,
        "crop_name": crop_name,
        "expected_yield": expected_yield,
        "actual_yield": actual_yield,
        "expense": expense,
        "income": income,
        "productivity": productivity,
        "profit": profit,
        "report_date": report_date,
        "land_area": land_area,
        "yield_per_acre": yield_per_acre,
        "status": status
    }


@app.route('/save_analytics', methods=['POST'])
def save_analytics():
    return redirect(url_for('analytics'))


@app.route('/decision')
def decision():
    return render_template("decision.html")


# ========================================
# NEW FEATURES: NOTIFICATIONS, ANALYTICS, PEST GUIDE, ENHANCED ADVISORY
# ========================================

# FEATURE 1: PEST & DISEASE KNOWLEDGE BASE
@app.route('/pest-guide')
def pest_guide():
    """Display pest and disease knowledge base"""
    from pest_disease_database import knowledge_base
    
    crops = knowledge_base.get_all_crops()
    return render_template(
        'pest_guide.html',
        crops=crops,
        system_status="Active"
    )


@app.route('/pest-detail/<disease_id>')
def pest_detail(disease_id):
    """Display detailed pest/disease information"""
    from pest_disease_database import knowledge_base
    
    disease = knowledge_base.get_disease_by_id(disease_id)
    pest = knowledge_base.get_pest_by_id(disease_id)
    detail = disease or pest
    
    if not detail:
        return render_template('404.html', message="Pest/Disease not found"), 404
    
    return render_template(
        'pest_detail.html',
        detail=detail,
        is_pest='pest' in detail.get('type', '').lower()
    )


@app.route('/search-pests', methods=['POST'])
def search_pests():
    """Search pests by symptom keyword"""
    from pest_disease_database import knowledge_base
    
    keyword = request.form.get('symptom', '')
    if not keyword:
        return render_template('pest_guide.html', crops=knowledge_base.get_all_crops(), error="Please enter a symptom")
    
    results = knowledge_base.search_by_symptom(keyword)
    return render_template(
        'pest_search_results.html',
        results=results,
        keyword=keyword
    )


# FEATURE 2: NOTIFICATIONS & ALERTS
@app.route('/alerts')
def view_alerts():
    """View farmer alerts and notifications"""
    from notifications import notification_manager
    
    farmer_id = request.args.get('farmer_id', type=int)
    if not farmer_id:
        return render_template('alerts.html', error="Farmer ID required", alerts=[])
    
    alerts = notification_manager.get_farmer_alerts(farmer_id, limit=20, unacknowledged_only=False)
    unacknowledged_count = sum(1 for a in alerts if not a.get('acknowledged'))
    
    return render_template(
        'alerts.html',
        alerts=alerts,
        unacknowledged_count=unacknowledged_count,
        farmer_id=farmer_id
    )


@app.route('/acknowledge-alert/<int:alert_id>', methods=['POST'])
def acknowledge_alert(alert_id):
    """Acknowledge/dismiss an alert"""
    from notifications import notification_manager
    
    success = notification_manager.acknowledge_alert(alert_id)
    farmer_id = request.form.get('farmer_id', type=int)
    
    if success:
        return redirect(url_for('view_alerts', farmer_id=farmer_id))
    else:
        return "Error acknowledging alert", 500


# FEATURE 3: ADVANCED ANALYTICS DASHBOARD
@app.route('/advanced-analytics')
def advanced_analytics():
    """Advanced analytics with historical trends"""
    farmer_id = request.args.get('farmer_id', type=int)
    
    try:
        conn = sqlite3.connect('farmer.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Fetch analytics data
        cursor.execute("""
            SELECT farmer_name, crop, land_area, actual_yield, productivity, profit
            FROM analytics
            WHERE farmer_name = (SELECT name FROM farmers WHERE farmer_id = ?)
            ORDER BY rowid DESC
            LIMIT 12
        """, (farmer_id,) if farmer_id else (1,))
        
        history = [dict(row) for row in cursor.fetchall()]
        
        # Calculate trends
        if len(history) >= 2:
            avg_productivity = sum(h.get('productivity', 0) for h in history) / len(history)
            avg_profit = sum(h.get('profit', 0) for h in history) / len(history)
        else:
            avg_productivity = history[0].get('productivity', 0) if history else 0
            avg_profit = history[0].get('profit', 0) if history else 0
        
        conn.close()
        
        return render_template(
            'advanced_analytics.html',
            history=history,
            avg_productivity=round(avg_productivity, 2),
            avg_profit=round(avg_profit, 2),
            data_points=len(history)
        )
    except Exception as e:
        return render_template(
            'advanced_analytics.html',
            error=f"Error loading analytics: {str(e)}",
            history=[],
            data_points=0
        )


# FEATURE 4: ENHANCED SMART ADVISORY WITH MANUAL INPUT & SUITABILITY ANALYSIS
@app.route('/smart-advisory-manual', methods=['GET', 'POST'])
def smart_advisory_manual():
    """Smart Advisory with manual input and crop suitability analysis"""
    from advisory_engine import CropSuitabilityAnalyzer, AdvancedRiskAnalyzer
    from notifications import notification_manager
    
    if request.method == 'POST':
        # Get manual inputs
        crop_name = request.form.get('crop_name', '').strip()
        soil_type = request.form.get('soil_type', '').strip()
        temperature = float(request.form.get('temperature', 30))
        humidity = float(request.form.get('humidity', 60))
        rainfall = float(request.form.get('rainfall', 0))
        moisture = request.form.get('moisture_level', 'Medium')
        irrigation_type = request.form.get('irrigation_type', '')
        wind_speed = float(request.form.get('wind_speed', 0))
        
        # Fetch live weather if location provided
        location = request.form.get('location', '')
        if location:
            live_weather = fetch_weather_api(location)
            if live_weather:
                temperature = live_weather.get('temperature', temperature)
                humidity = live_weather.get('humidity', humidity)
                rainfall = live_weather.get('rainfall', rainfall)
                wind_speed = live_weather.get('wind_speed', wind_speed)
        
        # Generate Smart Advisory
        advisory = generate_smart_advisory(
            crop_name, soil_type, temperature, humidity, rainfall, moisture, irrigation_type
        )
        
        # Analyze Crop Suitability
        suitability = CropSuitabilityAnalyzer.analyze_suitability(
            crop_name, temperature, humidity, rainfall, soil_type, moisture
        )
        
        # Analyze Detailed Risks
        detailed_risks = AdvancedRiskAnalyzer.analyze_detailed_risks(
            crop_name, soil_type, temperature, humidity, rainfall, moisture, wind_speed
        )
        
        # Check for critical alerts
        weather_data = {
            "temperature": temperature,
            "humidity": humidity,
            "rainfall": rainfall,
            "wind_speed": wind_speed
        }
        farm_data = {
            "crop_name": crop_name,
            "soil_type": soil_type,
            "moisture_level": moisture,
            "location": location or "Unknown"
        }
        alerts = notification_manager.check_critical_conditions(weather_data, farm_data)
        
        return render_template(
            'smart_advisory_enhanced.html',
            advisory=advisory,
            suitability=suitability,
            detailed_risks=detailed_risks,
            alerts=alerts,
            user_input={
                'crop_name': crop_name,
                'soil_type': soil_type,
                'temperature': temperature,
                'humidity': humidity,
                'rainfall': rainfall,
                'moisture': moisture,
                'irrigation_type': irrigation_type,
                'wind_speed': wind_speed,
                'location': location
            },
            last_updated=datetime.now().strftime("%d %b %Y, %I:%M %p")
        )
    
    return render_template('smart_advisory_manual.html')


# FEATURE 4: FARM INTELLIGENCE ENGINE
@app.route('/farm-intelligence/sensor-data')
def farm_intelligence_sensor_data():
    crop_name = request.args.get('crop_name', '')
    season = request.args.get('season', '')
    soil_type = request.args.get('soil_type', '')
    location = request.args.get('location', '')
    disease_status = request.args.get('disease_status', 'healthy')

    sensor_data = farm_engine.simulate_sensor_data(
        crop_name=crop_name,
        season=season,
        soil_type=soil_type,
        disease_status=disease_status,
        location=location
    )
    return jsonify(sensor_data)


@app.route('/farm_intelligence')
def farm_intelligence_alias():
    return redirect(url_for('farm_intelligence'))


@app.route('/smart-farm-decision-engine')
def smart_farm_decision_engine_alias():
    return redirect(url_for('farm_intelligence'))


@app.route('/farm-intelligence', methods=['GET', 'POST'])
def farm_intelligence():
    """Unified smart farm decision support system"""
    crop_aliases = {
        'corn': 'Maize',
        'corn_(maize)': 'Maize',
        'corn (maize)': 'Maize'
    }
    prefill_crop = request.args.get('crop_name', '').strip()
    prefill_crop = crop_aliases.get(prefill_crop.lower(), prefill_crop)

    prefills = {
        'crop_name': prefill_crop,
        'season': request.args.get('season', '').strip(),
        'soil_type': request.args.get('soil_type', '').strip(),
        'location': request.args.get('location', '').strip(),
        'disease_status': request.args.get('disease_status', 'healthy').strip() or 'healthy'
    }

    default_form_data = farm_engine.simulate_sensor_data(
        crop_name=prefills['crop_name'],
        season=prefills['season'],
        soil_type=prefills['soil_type'],
        disease_status=prefills['disease_status'],
        location=prefills['location']
    )

    if request.method == 'POST':
        try:
            data = {
                'crop_name': request.form.get('crop_name') or default_form_data['crop_name'],
                'season': request.form.get('season') or default_form_data['season'],
                'soil_type': request.form.get('soil_type') or default_form_data['soil_type'],
                'location': request.form.get('location') or default_form_data['location'],
                'ph': request.form.get('ph') or default_form_data['ph'],
                'nitrogen': request.form.get('nitrogen') or default_form_data['nitrogen'],
                'phosphorus': request.form.get('phosphorus') or default_form_data['phosphorus'],
                'potassium': request.form.get('potassium') or default_form_data['potassium'],
                'moisture': request.form.get('moisture') or default_form_data['moisture'],
                'temperature': request.form.get('temperature') or default_form_data['temperature'],
                'humidity': request.form.get('humidity') or default_form_data['humidity'],
                'weather_forecast': request.form.get('weather_forecast') or default_form_data['weather_forecast'],
                'disease_status': request.form.get('disease_status', 'healthy') or default_form_data['disease_status'],
                'last_updated': request.form.get('last_updated') or datetime.now().strftime("%d %b %Y, %I:%M:%S %p")
            }

            results = farm_engine.process_farm_data(data)

            return render_template(
                'farm_intelligence.html',
                results=results,
                form_data=data,
                page_mode="analysis",
                disease_prefill=bool(request.args.get('disease_status') or request.form.get('disease_status'))
            )

        except Exception as e:
            form_data = default_form_data.copy()
            form_data.update({key: value for key, value in request.form.items() if value is not None})
            return render_template(
                'farm_intelligence.html',
                error=str(e),
                form_data=form_data,
                page_mode="analysis"
            )

    return render_template(
        'farm_intelligence.html',
        form_data=default_form_data,
        page_mode="live",
        disease_prefill=bool(request.args.get('disease_status'))
    )


def ensure_climate_logs_table():
    mysql_conn = get_mysql_connection()
    if mysql_conn:
        cursor = mysql_conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS climate_logs (
                id INT AUTO_INCREMENT PRIMARY KEY,
                farmer_id INT NULL,
                location VARCHAR(160),
                crop_name VARCHAR(120),
                crop_stage VARCHAR(60),
                temperature FLOAT,
                humidity FLOAT,
                rainfall FLOAT,
                soil_moisture FLOAT NULL,
                risk_score INT,
                advisory TEXT,
                created_at DATETIME
            )
        """)
        mysql_conn.commit()
        cursor.close()
        mysql_conn.close()
        return

    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS climate_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farmer_id INTEGER,
            location TEXT,
            crop_name TEXT,
            crop_stage TEXT,
            temperature REAL,
            humidity REAL,
            rainfall REAL,
            soil_moisture REAL,
            risk_score INTEGER,
            advisory TEXT,
            created_at TEXT
        )
    """)
    conn.commit()
    conn.close()


def save_climate_log(farmer_id, form_data, report):
    ensure_climate_logs_table()
    advisory_summary = report["advisory"]["overview"]
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    current = report["current"]
    mysql_conn = get_mysql_connection()

    if mysql_conn:
        cursor = mysql_conn.cursor()
        cursor.execute("""
            INSERT INTO climate_logs
            (farmer_id, location, crop_name, crop_stage, temperature, humidity, rainfall, soil_moisture, risk_score, advisory, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            farmer_id,
            report["location"],
            form_data["crop_name"],
            form_data["crop_stage"],
            current["temperature"],
            current["humidity"],
            current["rainfall_probability"],
            form_data["soil_moisture"],
            report["risk"]["risk_score"],
            advisory_summary,
            created_at
        ))
        mysql_conn.commit()
        cursor.close()
        mysql_conn.close()
        return

    conn = sqlite3.connect('farmer.db')
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO climate_logs
        (farmer_id, location, crop_name, crop_stage, temperature, humidity, rainfall, soil_moisture, risk_score, advisory, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        farmer_id,
        report["location"],
        form_data["crop_name"],
        form_data["crop_stage"],
        current["temperature"],
        current["humidity"],
        current["rainfall_probability"],
        form_data["soil_moisture"],
        report["risk"]["risk_score"],
        advisory_summary,
        created_at
    ))
    conn.commit()
    conn.close()


def simulate_sustainable_iot(ph_value, moisture_value, land_size):
    now = datetime.now()
    hour_signal = now.hour + (now.minute / 60)
    moisture = float(moisture_value or 0)
    ph = float(ph_value or 7)
    land = float(land_size or 1)

    irrigation_pressure = max(15, min(95, round((100 - moisture) * 0.62 + land * 3.8 + abs(7 - ph) * 7 + (math.sin(hour_signal) + 1) * 6, 1)))
    nutrient_index = max(30, min(96, round(72 - abs(6.8 - ph) * 8 - max(0, 42 - moisture) * 0.35 + (math.cos(hour_signal / 2) + 1) * 5, 1)))
    pump_efficiency = max(55, min(98, round(88 - max(0, land - 3) * 1.6 + (math.sin(hour_signal / 3) + 1) * 3, 1)))
    cloud_sync = max(72, min(99, round(91 + math.sin(hour_signal / 4) * 4, 1)))

    if moisture < 35:
        irrigation = "High irrigation priority. Use split irrigation cycles today to restore root-zone moisture without runoff."
    elif moisture < 55:
        irrigation = "Moderate irrigation priority. A short irrigation cycle is enough if the upper soil layer feels dry."
    else:
        irrigation = "Moisture is stable. Avoid over-irrigation and monitor only the topsoil before the next cycle."

    if ph < 6.2:
        fertilizer = "Soil is slightly acidic. Prefer compost-enriched organic inputs and balanced phosphorus support."
    elif ph > 7.8:
        fertilizer = "Soil is alkaline. Use bio-fertilizer, farmyard manure, and micronutrient correction in light doses."
    elif moisture < 40:
        fertilizer = "Apply fertilizer only after light irrigation so nutrients move evenly into the root zone."
    else:
        fertilizer = "Field conditions are suitable for a balanced nutrient schedule with staged fertilizer application."

    return {
        "live_sensors": {
            "soil_ph": round(ph, 1),
            "soil_moisture": round(moisture, 1),
            "land_size": round(land, 2),
            "irrigation_pressure": irrigation_pressure,
            "nutrient_index": nutrient_index,
            "pump_efficiency": pump_efficiency,
            "cloud_sync": cloud_sync,
            "timestamp": now.strftime("%d %b %Y, %I:%M %p"),
        },
        "irrigation": irrigation,
        "fertilizer": fertilizer,
    }


def suggest_natural_farming(ph_value, moisture_value, soil_type):
    ph = float(ph_value or 7)
    moisture = float(moisture_value or 0)
    soil = (soil_type or "loam").strip().lower()

    soil_health = "Soil health is reasonably balanced. Keep organic matter cycling active."
    practices = []

    if ph < 6.3:
        soil_health = "Soil is on the acidic side, so organic buffering and slow nutrient release will help root health."
        practices.append("Use vermicompost, jeevamrut, and crop-residue mulch to gradually balance the soil reaction.")
    elif ph > 7.8:
        soil_health = "Soil is alkaline, so biological amendments are better than heavy chemical correction."
        practices.append("Use compost tea, green manure, and fermented bio-inputs to improve nutrient availability.")
    else:
        practices.append("Use farmyard manure and microbial bio-inputs to maintain steady soil carbon.")

    if moisture < 40:
        practices.append("Add mulching and cover crops to reduce evaporation and improve water retention.")
    else:
        practices.append("Maintain residue cover so moisture remains stable and earthworm activity improves.")

    if "sandy" in soil:
        practices.append("Use compost and biochar in small repeated doses to improve sandy soil structure.")
    elif "clay" in soil or "black" in soil:
        practices.append("Use raised organic beds and residue incorporation to improve aeration in heavier soil.")
    else:
        practices.append("Use mixed compost and green leaf manure to sustain a balanced root zone.")

    return {
        "soil_health": soil_health,
        "practices": practices[:3],
    }


def suggest_agristack_schemes(land_size, crop_name):
    land = float(land_size or 0)
    crop = (crop_name or "crop").strip()
    schemes = []

    pm_kisan_status = "Likely eligible as a small or medium landholder." if land <= 5 else "Eligibility may depend on ownership records and state verification."
    schemes.append({
        "name": "PM-KISAN",
        "tag": "Income support",
        "eligibility": pm_kisan_status,
        "action": "Keep land record, Aadhaar, and bank linkage ready for direct benefit transfer simulation.",
    })

    schemes.append({
        "name": "PMFBY Crop Insurance",
        "tag": "Risk protection",
        "eligibility": f"Recommended for {crop} growers to reduce financial loss from pest or yield damage.",
        "action": "Insurance enrollment is more useful before the main crop cycle starts.",
    })

    schemes.append({
        "name": "Soil Health Card",
        "tag": "Input optimization",
        "eligibility": "Useful for all farms where nutrient planning and fertilizer savings are a priority.",
        "action": "Use soil test insights to align fertilizer and natural input planning.",
    })

    if land >= 2:
        schemes.append({
            "name": "Kisan Credit Card",
            "tag": "Working capital",
            "eligibility": "Likely useful where seasonal input spending is high and short-term credit support is needed.",
            "action": "Prepare land and crop records for credit readiness simulation.",
        })

    return schemes[:4]


def suggest_resilient_crops(ph_value, moisture_value, soil_type, land_size, current_crop):
    ph = float(ph_value or 7)
    moisture = float(moisture_value or 0)
    land = float(land_size or 1)
    soil = (soil_type or "loam").strip().lower()
    current_crop_key = (current_crop or "").strip().lower()

    candidates = [
        {"crop": "Millet", "score": 58, "reason": "Works well where water efficiency and low-input resilience are important."},
        {"crop": "Pigeon Pea", "score": 56, "reason": "Supports drought resilience and improves soil through biological nitrogen support."},
        {"crop": "Sorghum", "score": 54, "reason": "Performs steadily in warm conditions and can tolerate moisture stress better than many cereals."},
        {"crop": "Groundnut", "score": 52, "reason": "Useful in lighter soils with careful moisture management and moderate land size."},
        {"crop": "Cowpea", "score": 50, "reason": "A resilient pulse option that fits low-input sustainable systems."},
        {"crop": "Green Gram", "score": 48, "reason": "Short-duration pulse with lower input pressure and better diversification value."},
    ]

    for item in candidates:
        if item["crop"].lower() == current_crop_key:
            item["score"] -= 12

        if moisture < 40 and item["crop"] in ["Millet", "Sorghum", "Cowpea", "Pigeon Pea"]:
            item["score"] += 16
        if moisture >= 45 and item["crop"] in ["Green Gram", "Groundnut"]:
            item["score"] += 10
        if "sandy" in soil and item["crop"] in ["Groundnut", "Cowpea", "Millet"]:
            item["score"] += 12
        if "clay" in soil or "black" in soil:
            if item["crop"] in ["Pigeon Pea", "Sorghum", "Green Gram"]:
                item["score"] += 10
        if 6.2 <= ph <= 7.8:
            item["score"] += 6
        if land <= 2.5 and item["crop"] in ["Green Gram", "Cowpea", "Millet"]:
            item["score"] += 7

    ranked = sorted(candidates, key=lambda item: item["score"], reverse=True)
    return ranked[:3]


def suggest_sustainable_solutions(land_size, moisture_value, soil_type):
    land = float(land_size or 1)
    moisture = float(moisture_value or 0)
    soil = (soil_type or "loam").strip().lower()
    ideas = [
        "Use crop residue composting instead of field burning to recover nutrients and improve soil carbon.",
        "Convert cattle and organic waste into biogas slurry for cleaner fuel and nutrient-rich field input.",
        "Reuse wash water and roof-water collection for nursery or border-tree irrigation where practical.",
    ]

    if land >= 3:
        ideas.append("A small farm biogas unit can reduce fuel cost and convert waste into usable slurry.")
    if moisture < 40:
        ideas.append("Use mulching from farm waste to reduce water loss and cut irrigation frequency.")
    if "sandy" in soil:
        ideas.append("Blend composted waste with sandy soil to improve water-holding capacity and microbial activity.")

    return ideas[:4]


def build_blockchain_log(form_data, module_status):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    raw_payload = json.dumps({
        "timestamp": timestamp,
        "inputs": form_data,
        "modules": module_status,
    }, sort_keys=True)
    digest = hashlib.sha256(raw_payload.encode("utf-8")).hexdigest()
    return {
        "timestamp": timestamp,
        "hash": f"{digest[:12]}...{digest[-12:]}",
        "block_id": digest[:16].upper(),
    }


@app.route('/sustainable-farming-hub', methods=['GET', 'POST'])
def sustainable_farming_hub():
    os.makedirs(DISEASE_UPLOAD_FOLDER, exist_ok=True)

    form_data = {
        "crop_name": request.form.get("crop_name", request.args.get("crop_name", "")).strip(),
        "soil_type": request.form.get("soil_type", request.args.get("soil_type", "")).strip(),
        "soil_ph": request.form.get("soil_ph", request.args.get("soil_ph", "6.8")).strip() or "6.8",
        "moisture": request.form.get("moisture", request.args.get("moisture", "45")).strip() or "45",
        "land_size": request.form.get("land_size", request.args.get("land_size", "2.0")).strip() or "2.0",
    }

    hub_report = None
    drone_result = None
    image_url = None
    error = None

    if request.method == 'POST':
        try:
            crop_name = form_data["crop_name"] or "Mixed Crop"
            soil_type = form_data["soil_type"] or "Loam"
            soil_ph = float(form_data["soil_ph"])
            moisture = float(form_data["moisture"])
            land_size = float(form_data["land_size"])

            precision = simulate_sustainable_iot(soil_ph, moisture, land_size)
            natural = suggest_natural_farming(soil_ph, moisture, soil_type)
            schemes = suggest_agristack_schemes(land_size, crop_name)
            resilient_crops = suggest_resilient_crops(soil_ph, moisture, soil_type, land_size, crop_name)
            sustainable_solutions = suggest_sustainable_solutions(land_size, moisture, soil_type)

            uploaded_file = request.files.get("crop_image")
            if uploaded_file and uploaded_file.filename:
                if not allowed_image_file(uploaded_file.filename):
                    error = "Unsupported file type. Please upload PNG, JPG, JPEG, or WEBP image."
                else:
                    safe_name = secure_filename(uploaded_file.filename)
                    timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
                    stored_filename = f"{timestamp}_{safe_name}"
                    image_path = os.path.join(DISEASE_UPLOAD_FOLDER, stored_filename)
                    uploaded_file.save(image_path)
                    drone_result = analyze_crop_image(image_path, crop_name=crop_name)
                    relative_path = os.path.join("uploads", "disease_scans", stored_filename).replace("\\", "/")
                    image_url = url_for("runtime_upload", filename=stored_filename)

            module_status = {
                "precision": precision["live_sensors"]["cloud_sync"],
                "drone": drone_result["confidence_score"] if drone_result else 82,
                "schemes": len(schemes),
                "resilience": resilient_crops[0]["score"] if resilient_crops else 0,
            }

            hub_report = {
                "precision": precision,
                "drone": drone_result,
                "natural": natural,
                "schemes": schemes,
                "resilient_crops": resilient_crops,
                "sustainable_solutions": sustainable_solutions,
                "cloud_label": "Cloud Data Integration Active",
                "blockchain_log": build_blockchain_log(form_data, module_status),
                "generated_at": datetime.now().strftime("%d %b %Y, %I:%M %p"),
            }
        except Exception:
            if not error:
                error = "The sustainable farming hub could not process this request. Please review the input values and try again."

    return render_template(
        'sustainable_farming_hub.html',
        form_data=form_data,
        report=hub_report,
        image_url=image_url,
        error=error,
        page_mode="analysis" if request.method == 'POST' else "live"
    )


@app.route('/climate-intelligence', methods=['GET', 'POST'])
def climate_intelligence():
    form_data = {
        "location": request.args.get('location', '').strip(),
        "crop_name": request.args.get('crop_name', '').strip(),
        "crop_stage": request.args.get('crop_stage', 'growing').strip() or 'growing',
        "soil_type": request.args.get('soil_type', '').strip(),
        "soil_moisture": request.args.get('soil_moisture', '').strip(),
    }

    if request.method == 'POST':
        form_data.update({
            "location": request.form.get('location', '').strip(),
            "crop_name": request.form.get('crop_name', '').strip(),
            "crop_stage": request.form.get('crop_stage', 'growing').strip() or 'growing',
            "soil_type": request.form.get('soil_type', '').strip(),
            "soil_moisture": request.form.get('soil_moisture', '').strip(),
        })

        try:
            if build_climate_report is None or ClimateInput is None:
                raise ClimateIntelligenceError("Climate engine is not available in this environment.")

            report = build_climate_report(
                ClimateInput(
                    location=form_data["location"],
                    crop_name=form_data["crop_name"],
                    crop_stage=form_data["crop_stage"],
                    soil_type=form_data["soil_type"],
                    soil_moisture=request.form.get('soil_moisture', type=float)
                )
            )
            save_climate_log(
                request.form.get('farmer_id', type=int) or request.args.get('farmer_id', type=int),
                {
                    **form_data,
                    "soil_moisture": request.form.get('soil_moisture', type=float)
                },
                report
            )

            return render_template(
                'climate_intelligence.html',
                form_data=form_data,
                report=report,
                page_mode="analysis"
            )
        except ClimateIntelligenceError as exc:
            return render_template(
                'climate_intelligence.html',
                form_data=form_data,
                error=str(exc),
                page_mode="analysis"
            )
        except Exception:
            return render_template(
                'climate_intelligence.html',
                form_data=form_data,
                error="Unable to process the live climate request right now. Please try again in a moment.",
                page_mode="analysis"
            )

    return render_template(
        'climate_intelligence.html',
        form_data=form_data,
        page_mode="live"
    )


# Run App
if __name__ == "__main__":
    app.run(debug=True)
