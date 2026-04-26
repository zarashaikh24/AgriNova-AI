"""
Smart Farm Decision Engine
Unified farm monitoring, recommendation, and impact estimation logic.
"""

from datetime import datetime
import random


class FarmIntelligenceEngine:
    def __init__(self):
        self.crop_profiles = {
            "rice": {
                "soil_types": ["clay", "loam"],
                "ph_range": (5.5, 7.0),
                "seasons": ["kharif", "monsoon"],
                "temp_range": (24, 33),
                "humidity_range": (68, 92),
                "moisture_range": (58, 85),
                "npk_ranges": {"n": (28, 48), "p": (14, 26), "k": (20, 34)},
                "base_yield": 26.0,
                "base_profit": 68000,
                "alternative": "Maize"
            },
            "wheat": {
                "soil_types": ["loam", "sandy loam"],
                "ph_range": (6.0, 7.5),
                "seasons": ["rabi", "winter"],
                "temp_range": (14, 27),
                "humidity_range": (38, 64),
                "moisture_range": (36, 62),
                "npk_ranges": {"n": (24, 42), "p": (14, 22), "k": (18, 30)},
                "base_yield": 21.0,
                "base_profit": 56000,
                "alternative": "Maize"
            },
            "cotton": {
                "soil_types": ["black", "loam"],
                "ph_range": (6.2, 8.0),
                "seasons": ["kharif", "summer"],
                "temp_range": (24, 36),
                "humidity_range": (46, 72),
                "moisture_range": (32, 58),
                "npk_ranges": {"n": (22, 38), "p": (12, 20), "k": (20, 32)},
                "base_yield": 18.0,
                "base_profit": 72000,
                "alternative": "Wheat"
            },
            "maize": {
                "soil_types": ["loam", "sandy loam"],
                "ph_range": (5.8, 7.2),
                "seasons": ["kharif", "summer"],
                "temp_range": (21, 32),
                "humidity_range": (48, 74),
                "moisture_range": (35, 60),
                "npk_ranges": {"n": (24, 40), "p": (12, 20), "k": (16, 28)},
                "base_yield": 23.0,
                "base_profit": 60000,
                "alternative": "Rice"
            }
        }

    def _normalize(self, value):
        return str(value or "").strip().lower().replace("_", " ")

    def _profile(self, crop_name):
        return self.crop_profiles.get(self._normalize(crop_name))

    def _clamp(self, value, minimum, maximum, decimals=1):
        return round(max(minimum, min(maximum, value)), decimals)

    def _choice(self, values, fallback):
        return values[random.randrange(len(values))] if values else fallback

    def simulate_sensor_data(self, crop_name="", season="", soil_type="", disease_status="healthy", location=""):
        crop_key = self._normalize(crop_name)
        season_key = self._normalize(season)
        soil_key = self._normalize(soil_type)
        profile = self._profile(crop_name) or self.crop_profiles["rice"]

        crop_name = crop_name or "Rice"
        season = season or self._choice([item.title() for item in profile["seasons"]], "Kharif")
        soil_type = soil_type or self._choice([item.title() for item in profile["soil_types"]], "Loam")
        disease_status = disease_status or "healthy"
        location = location or "Pune"

        temperature = random.uniform(*profile["temp_range"])
        humidity = random.uniform(*profile["humidity_range"])
        moisture = random.uniform(*profile["moisture_range"])
        ph = random.uniform(profile["ph_range"][0] - 0.5, profile["ph_range"][1] + 0.6)
        n = random.uniform(*profile["npk_ranges"]["n"])
        p = random.uniform(*profile["npk_ranges"]["p"])
        k = random.uniform(*profile["npk_ranges"]["k"])

        if disease_status == "mild":
            humidity += random.uniform(6, 10)
            temperature += random.uniform(0.5, 2.5)
        elif disease_status == "severe":
            humidity += random.uniform(10, 16)
            temperature += random.uniform(1.0, 3.5)
            moisture += random.uniform(-6, 4)

        if season_key in {"summer"}:
            temperature += random.uniform(2, 5)
            humidity -= random.uniform(4, 10)
            moisture -= random.uniform(4, 9)
        elif season_key in {"winter", "rabi"}:
            temperature -= random.uniform(2, 5)
            humidity += random.uniform(-2, 4)
        elif season_key in {"monsoon", "kharif"}:
            humidity += random.uniform(4, 10)
            moisture += random.uniform(4, 10)

        if soil_key == "sandy loam":
            moisture -= random.uniform(2, 6)
            ph += random.uniform(0.0, 0.3)
        elif soil_key == "clay":
            moisture += random.uniform(2, 5)
        elif soil_key == "red":
            n -= random.uniform(3, 8)
            p -= random.uniform(1, 4)
        elif soil_key == "black":
            k += random.uniform(2, 5)

        rainfall_hint = humidity > 78 or season_key in {"monsoon", "kharif"}
        weather_forecast = "Rain" if rainfall_hint and random.random() > 0.32 else "No Rain"

        return {
            "crop_name": crop_name.title() if crop_key in self.crop_profiles else crop_name,
            "season": season.title(),
            "soil_type": soil_type.title(),
            "location": location,
            "ph": f"{self._clamp(ph, 4.5, 9.0):.1f}",
            "nitrogen": f"{self._clamp(n, 5, 60):.1f}",
            "phosphorus": f"{self._clamp(p, 4, 40):.1f}",
            "potassium": f"{self._clamp(k, 6, 50):.1f}",
            "moisture": f"{self._clamp(moisture, 10, 95):.1f}",
            "temperature": f"{self._clamp(temperature, 8, 45):.1f}",
            "humidity": f"{self._clamp(humidity, 18, 98):.1f}",
            "weather_forecast": weather_forecast,
            "disease_status": disease_status,
            "last_updated": datetime.now().strftime("%d %b %Y, %I:%M:%S %p"),
            "sensor_state": "Live stream active",
            "sensor_source": "Virtual IoT field sensors"
        }

    def analyze_soil(self, ph, n, p, k):
        if ph < 6.0:
            ph_status = "Acidic"
            ph_color = "red"
        elif ph <= 7.5:
            ph_status = "Neutral"
            ph_color = "green"
        else:
            ph_status = "Alkaline"
            ph_color = "yellow"

        deficiencies = []
        if n < 20:
            deficiencies.append("Nitrogen")
        if p < 12:
            deficiencies.append("Phosphorus")
        if k < 15:
            deficiencies.append("Potassium")

        nutrient_average = (n + p + k) / 3
        fertility_score = self._clamp((nutrient_average / 35) * 100, 0, 100)

        if fertility_score >= 75 and not deficiencies:
            fertility_status = "Strong"
            soil_message = "Soil nutrition is supporting healthy crop growth."
        elif fertility_score >= 50:
            fertility_status = "Moderate"
            soil_message = "Soil is workable, but nutrient balancing can improve stability."
        else:
            fertility_status = "Weak"
            soil_message = "Soil fertility is under pressure and needs correction."

        return {
            "ph_status": ph_status,
            "ph_color": ph_color,
            "deficiencies": deficiencies,
            "fertility_score": fertility_score,
            "fertility_status": fertility_status,
            "soil_message": soil_message
        }

    def irrigation_decision(self, moisture, weather_forecast, temperature):
        if moisture < 28:
            decision = "Irrigation Required"
            reason = "Soil moisture is critically low and root-zone stress can rise quickly."
            advice = "Run irrigation during early morning or evening."
            color = "red"
        elif moisture < 42:
            decision = "Irrigation Soon"
            reason = "Moisture is falling below the safe operating zone."
            advice = "Prepare a short irrigation cycle within the next few hours."
            color = "yellow"
        elif moisture > 78:
            decision = "Stop Irrigation"
            reason = "Moisture is already high and waterlogging risk is increasing."
            advice = "Keep pumps off and inspect drainage channels."
            color = "yellow"
        else:
            decision = "Monitor Moisture"
            reason = "Moisture is in a usable range for the current crop condition."
            advice = "Continue observation before changing irrigation volume."
            color = "green"

        if weather_forecast.lower() == "rain":
            if decision in {"Irrigation Required", "Irrigation Soon"}:
                decision = "Delay Irrigation"
                reason = "Rain is expected, so immediate irrigation can be reduced."
                advice = "Wait for rainfall update and recheck moisture after the weather event."
            else:
                advice = "Reduce irrigation and prepare runoff management before rain."
            color = "yellow"

        if temperature > 36 and moisture < 45 and weather_forecast.lower() != "rain":
            advice = "Use split irrigation because heat stress can accelerate moisture loss."
            if color == "green":
                color = "yellow"

        return {
            "decision": decision,
            "reason": reason,
            "advice": advice,
            "color": color
        }

    def weather_impact(self, temperature, humidity, weather_forecast):
        alerts = []
        summary_parts = []

        if temperature >= 37:
            alerts.append("Heat stress warning - protect crop canopy and reduce midday irrigation loss.")
            summary_parts.append("high temperature is stressing the crop")
        elif temperature <= 12:
            alerts.append("Cold stress watch - protect sensitive crop stages.")
            summary_parts.append("temperature is below the comfortable crop band")

        if humidity >= 85:
            alerts.append("High humidity - fungal pressure is likely to rise.")
            summary_parts.append("humidity is creating fungal-friendly conditions")
        elif humidity <= 30:
            alerts.append("Low humidity - field can dry out faster than expected.")
            summary_parts.append("air is dry and can increase evapotranspiration")

        if weather_forecast.lower() == "rain":
            alerts.append("Rain forecast - reduce irrigation and check drainage readiness.")
            summary_parts.append("rainfall can change water planning")

        if len(alerts) >= 3:
            risk_level = "High"
            color = "red"
        elif alerts:
            risk_level = "Medium"
            color = "yellow"
        else:
            risk_level = "Low"
            color = "green"

        summary = "; ".join(summary_parts) if summary_parts else "weather conditions are stable for routine field activity"

        return {
            "alerts": alerts,
            "risk_level": risk_level,
            "color": color,
            "summary": summary
        }

    def disease_risk(self, humidity, temperature, disease_status):
        risk_score = 1
        drivers = []

        if humidity >= 85:
            risk_score += 3
            drivers.append("very high humidity")
        elif humidity >= 72:
            risk_score += 2
            drivers.append("high humidity")

        if 22 <= temperature <= 32:
            risk_score += 2
            drivers.append("temperature suitable for fungal spread")
        elif temperature > 35:
            risk_score += 1
            drivers.append("heat-stressed crop may become vulnerable")

        if disease_status == "mild":
            risk_score += 2
            drivers.append("mild disease signal from detection module")
        elif disease_status == "severe":
            risk_score += 4
            drivers.append("severe disease signal from detection module")

        if risk_score >= 7:
            level = "High"
            color = "red"
        elif risk_score >= 4:
            level = "Medium"
            color = "yellow"
        else:
            level = "Low"
            color = "green"

        return {
            "level": level,
            "color": color,
            "score": min(10, risk_score),
            "summary": ", ".join(drivers) if drivers else "no strong disease drivers detected"
        }

    def crop_suitability_analysis(self, crop_name, soil_type, ph, season):
        profile = self._profile(crop_name)
        if not profile:
            return {
                "suitable": False,
                "alternative": "Consult local agricultural expert",
                "reason": "Crop is not available in the current intelligence model."
            }

        soil_key = self._normalize(soil_type)
        season_key = self._normalize(season)
        reasons = []
        suitable = True

        if soil_key not in profile["soil_types"]:
            suitable = False
            reasons.append(f"{soil_type} soil is outside the preferred range")

        if not (profile["ph_range"][0] <= ph <= profile["ph_range"][1]):
            suitable = False
            reasons.append(f"soil pH {ph:.1f} is outside the preferred band")

        if season_key not in profile["seasons"]:
            suitable = False
            reasons.append(f"{season} season does not match the typical growing window")

        if suitable:
            return {
                "suitable": True,
                "alternative": None,
                "reason": "Crop, season, soil type, and pH are aligned well for this field."
            }

        return {
            "suitable": False,
            "alternative": profile.get("alternative", "Consult expert"),
            "reason": "; ".join(reasons)
        }

    def recommend_best_crop(self, season, soil_type, ph, temperature, humidity, moisture, disease_status):
        recommendations = []
        season_key = self._normalize(season)
        soil_key = self._normalize(soil_type)

        for crop_name, profile in self.crop_profiles.items():
            score = 0
            reasons = []

            if soil_key in profile["soil_types"]:
                score += 25
                reasons.append("soil type matched")

            if season_key in profile["seasons"]:
                score += 22
                reasons.append("season matched")

            if profile["ph_range"][0] <= ph <= profile["ph_range"][1]:
                score += 18
                reasons.append("soil pH aligned")

            if profile["temp_range"][0] <= temperature <= profile["temp_range"][1]:
                score += 12
                reasons.append("temperature aligned")

            if profile["humidity_range"][0] <= humidity <= profile["humidity_range"][1]:
                score += 10
                reasons.append("humidity aligned")

            if profile["moisture_range"][0] <= moisture <= profile["moisture_range"][1]:
                score += 10
                reasons.append("moisture aligned")

            if disease_status == "severe":
                score -= 8
            elif disease_status == "mild":
                score -= 4

            recommendations.append({
                "crop_name": crop_name.title(),
                "score": self._clamp(score, 0, 100, decimals=0),
                "summary": ", ".join(reasons[:3]) if reasons else "needs closer review"
            })

        recommendations.sort(key=lambda item: item["score"], reverse=True)
        best_crop = recommendations[0]
        backup_crop = recommendations[1] if len(recommendations) > 1 else recommendations[0]

        if best_crop["score"] >= 75:
            suitability_label = "Strong Match"
        elif best_crop["score"] >= 55:
            suitability_label = "Good Match"
        else:
            suitability_label = "Conditional Match"

        return {
            "best_crop": best_crop["crop_name"],
            "backup_crop": backup_crop["crop_name"],
            "score": int(best_crop["score"]),
            "suitability_label": suitability_label,
            "summary": best_crop["summary"],
            "top_options": recommendations[:3]
        }

    def calculate_risk_score(self, soil_analysis, irrigation, weather, disease, crop_suitability):
        score = 0

        if soil_analysis["ph_color"] == "red":
            score += 2
        elif soil_analysis["ph_color"] == "yellow":
            score += 1

        score += len(soil_analysis["deficiencies"])

        if irrigation["color"] == "red":
            score += 3
        elif irrigation["color"] == "yellow":
            score += 1

        if weather["risk_level"] == "High":
            score += 3
        elif weather["risk_level"] == "Medium":
            score += 1

        if disease["level"] == "High":
            score += 4
        elif disease["level"] == "Medium":
            score += 2

        if not crop_suitability["suitable"]:
            score += 2

        if score >= 10:
            level = "High"
            color = "red"
        elif score >= 5:
            level = "Medium"
            color = "yellow"
        else:
            level = "Low"
            color = "green"

        return {
            "score": min(15, score),
            "level": level,
            "color": color
        }

    def generate_action_plan(self, soil_analysis, irrigation, weather, disease, crop_suitability):
        immediate = []
        monitor = []
        avoid = []

        if irrigation["decision"] in {"Irrigation Required", "Irrigation Soon"}:
            immediate.append(irrigation["advice"])
        elif irrigation["decision"] == "Stop Irrigation":
            immediate.append("Pause irrigation until excess water drains from the field.")
        elif irrigation["decision"] == "Delay Irrigation":
            immediate.append("Hold irrigation until the next rain cycle or sensor update.")

        if soil_analysis["deficiencies"]:
            immediate.append(f"Correct low nutrients: {', '.join(soil_analysis['deficiencies'])}.")
        else:
            immediate.append("Maintain balanced fertilizer because nutrient levels are stable.")

        if disease["level"] == "High":
            immediate.append("Inspect crop rows immediately and begin disease control treatment where symptoms appear.")
        elif disease["level"] == "Medium":
            immediate.append("Increase scouting frequency for disease spread across the field.")

        if not crop_suitability["suitable"]:
            immediate.append(f"Use {crop_suitability['alternative']} as the fallback planning option for the next cycle.")

        monitor.extend([
            "Recheck moisture and temperature after the next sensor refresh.",
            "Track humidity changes around sunrise and evening.",
            "Inspect leaf surfaces for spots, curl, or fungal growth.",
            "Watch nutrient response after the next fertilizer cycle."
        ])
        monitor.extend(weather["alerts"])

        avoid.extend([
            "Avoid heavy irrigation during peak afternoon heat.",
            "Avoid fertilizer application just before expected rainfall.",
            "Avoid ignoring field drainage when humidity stays high."
        ])

        if soil_analysis["deficiencies"]:
            fertilizer_suggestions = [f"Apply targeted inputs for {item} deficiency." for item in soil_analysis["deficiencies"]]
        else:
            fertilizer_suggestions = ["Use balanced NPK application and maintain the current nutrient schedule."]

        soil_correction = (
            "Apply lime or dolomite gradually to raise pH." if soil_analysis["ph_status"] == "Acidic"
            else "Use gypsum or sulfur-based correction to moderate alkalinity." if soil_analysis["ph_status"] == "Alkaline"
            else "Maintain current pH and focus on balanced nutrient application."
        )

        disease_prevention = (
            "Improve airflow, avoid leaf wetness, and monitor infected patches closely."
            if disease["level"] != "Low"
            else "Keep routine disease scouting active and maintain clean irrigation practice."
        )

        return {
            "immediate": immediate,
            "monitor": monitor[:5],
            "avoid": avoid,
            "irrigation_advice": irrigation["advice"],
            "fertilizer_suggestions": fertilizer_suggestions,
            "disease_prevention": disease_prevention,
            "soil_correction": soil_correction
        }

    def estimate_impact(self, crop_name, health_score, risk_score, fertility_score, ai_recommendation, crop_suitability):
        profile = self._profile(crop_name) or self.crop_profiles["rice"]
        base_yield = profile["base_yield"]
        base_profit = profile["base_profit"]

        health_multiplier = 0.62 + (health_score / 100) * 0.48
        fertility_multiplier = 0.72 + (fertility_score / 100) * 0.35
        risk_penalty = 1 - (risk_score["score"] / 30)
        recommendation_bonus = 1.04 if ai_recommendation["best_crop"].lower() == self._normalize(crop_name) else 0.92
        suitability_bonus = 1.0 if crop_suitability["suitable"] else 0.88

        expected_yield = self._clamp(
            base_yield * health_multiplier * fertility_multiplier * risk_penalty * suitability_bonus,
            base_yield * 0.45,
            base_yield * 1.25
        )
        profit_estimate = round(
            base_profit * (expected_yield / base_yield) * recommendation_bonus * suitability_bonus
        )
        productivity = int(self._clamp((expected_yield / (base_yield * 1.05)) * 100, 35, 100, decimals=0))

        return {
            "expected_yield": expected_yield,
            "profit_estimate": profit_estimate,
            "productivity": productivity,
            "risk_score": risk_score["score"]
        }

    def generate_crop_calendar(self, crop_name, season):
        crop_key = self._normalize(crop_name)
        season_label = season.title() if season else "Current Season"

        calendars = {
            "rice": [
                f"Week 1 ({season_label}): Soil preparation and puddling",
                "Week 2: Seed sowing or transplanting setup",
                "Week 4: Nutrient monitoring and first nitrogen review",
                "Week 6: Disease inspection and weed control",
                "Week 8: Irrigation review and standing water adjustment",
                "Week 16: Harvest preparation and grain maturity check"
            ],
            "wheat": [
                f"Week 1 ({season_label}): Soil preparation and seed-bed leveling",
                "Week 2: Sowing and moisture establishment",
                "Week 4: Nutrient monitoring and root-zone review",
                "Week 6: Disease inspection and tillering watch",
                "Week 8: Irrigation review before heading stage",
                "Week 16: Harvest readiness and grain filling check"
            ],
            "cotton": [
                f"Week 1 ({season_label}): Land preparation and bed formation",
                "Week 2: Sowing and germination tracking",
                "Week 4: Nutrient monitoring and canopy growth review",
                "Week 6: Disease inspection and pest scouting",
                "Week 8: Irrigation review during flowering",
                "Week 18: Harvest stage and boll maturity check"
            ],
            "maize": [
                f"Week 1 ({season_label}): Soil preparation and seed placement",
                "Week 2: Emergence inspection and gap filling",
                "Week 4: Nutrient monitoring and vegetative growth check",
                "Week 6: Disease inspection and leaf health review",
                "Week 8: Irrigation review during tasseling window",
                "Week 14: Harvest stage and grain maturity planning"
            ]
        }

        return calendars.get(crop_key, [
            f"Week 1 ({season_label}): Soil preparation",
            "Week 2: Sowing",
            "Week 4: Nutrient monitoring",
            "Week 6: Disease inspection",
            "Week 8: Irrigation review",
            "Week 14: Harvest stage planning"
        ])

    def process_farm_data(self, data):
        crop_name = data.get("crop_name", "").strip()
        season = data.get("season", "").strip()
        soil_type = data.get("soil_type", "").strip()
        location = data.get("location", "").strip() or "Pune"
        ph = float(data.get("ph", 7.0))
        n = float(data.get("nitrogen", 25))
        p = float(data.get("phosphorus", 15))
        k = float(data.get("potassium", 20))
        moisture = float(data.get("moisture", 50))
        temperature = float(data.get("temperature", 25))
        humidity = float(data.get("humidity", 60))
        weather_forecast = data.get("weather_forecast", "No Rain")
        disease_status = data.get("disease_status", "healthy")

        soil_analysis = self.analyze_soil(ph, n, p, k)
        irrigation = self.irrigation_decision(moisture, weather_forecast, temperature)
        weather = self.weather_impact(temperature, humidity, weather_forecast)
        disease = self.disease_risk(humidity, temperature, disease_status)
        crop_suitability = self.crop_suitability_analysis(crop_name, soil_type, ph, season)
        ai_recommendation = self.recommend_best_crop(season, soil_type, ph, temperature, humidity, moisture, disease_status)
        risk_score = self.calculate_risk_score(soil_analysis, irrigation, weather, disease, crop_suitability)
        action_plan = self.generate_action_plan(soil_analysis, irrigation, weather, disease, crop_suitability)
        crop_calendar = self.generate_crop_calendar(crop_name, season)

        health_score = self._clamp(
            100
            - (risk_score["score"] * 5.5)
            - (8 if soil_analysis["deficiencies"] else 0)
            - (6 if not crop_suitability["suitable"] else 0),
            18,
            97,
            decimals=0
        )

        impact = self.estimate_impact(
            crop_name,
            health_score,
            risk_score,
            soil_analysis["fertility_score"],
            ai_recommendation,
            crop_suitability
        )

        sensor_summary = {
            "location": location,
            "moisture": f"{moisture:.1f}%",
            "temperature": f"{temperature:.1f} C",
            "humidity": f"{humidity:.1f}%",
            "ph": f"{ph:.1f}",
            "npk": f"N {n:.1f} | P {p:.1f} | K {k:.1f}",
            "weather_forecast": weather_forecast,
            "disease_status": disease_status.title(),
            "last_updated": data.get("last_updated") or datetime.now().strftime("%d %b %Y, %I:%M:%S %p")
        }

        return {
            "health_score": int(health_score),
            "soil_analysis": soil_analysis,
            "irrigation": irrigation,
            "weather": weather,
            "disease": disease,
            "crop_suitability": crop_suitability,
            "ai_decision": ai_recommendation,
            "risk_score": risk_score,
            "impact": impact,
            "action_plan": action_plan,
            "crop_calendar": crop_calendar,
            "sensor_summary": sensor_summary
        }


farm_engine = FarmIntelligenceEngine()
