"""
Advanced Advisory Engine for AgriSense AI
Modularized recommendation system with crop suitability analysis and enhanced risk categorization
"""

# Crop suitability data - temperature, humidity, rainfall ranges
CROP_PROFILES = {
    "Tomato": {
        "ideal_temperature": {"min": 18, "max": 28},
        "ideal_humidity": {"min": 40, "max": 75},
        "ideal_rainfall": {"min": 20, "max": 60},
        "ideal_moisture": {"min": 40, "max": 70},
        "suitable_soils": ["loamy", "sandy loam", "clay loam"],
        "irrigation_needs": "High",
        "growth_season": "3-4 months",
        "critical_temp_high": 35,
        "critical_temp_low": 10
    },
    "Potato": {
        "ideal_temperature": {"min": 15, "max": 25},
        "ideal_humidity": {"min": 45, "max": 80},
        "ideal_rainfall": {"min": 40, "max": 80},
        "ideal_moisture": {"min": 50, "max": 80},
        "suitable_soils": ["loamy", "sandy loam"],
        "irrigation_needs": "High",
        "growth_season": "3-4 months",
        "critical_temp_high": 30,
        "critical_temp_low": 5
    },
    "Corn": {
        "ideal_temperature": {"min": 20, "max": 32},
        "ideal_humidity": {"min": 50, "max": 75},
        "ideal_rainfall": {"min": 50, "max": 100},
        "ideal_moisture": {"min": 45, "max": 75},
        "suitable_soils": ["loamy", "clay loam"],
        "irrigation_needs": "Medium",
        "growth_season": "4-5 months",
        "critical_temp_high": 38,
        "critical_temp_low": 8
    },
    "Wheat": {
        "ideal_temperature": {"min": 12, "max": 25},
        "ideal_humidity": {"min": 35, "max": 70},
        "ideal_rainfall": {"min": 30, "max": 80},
        "ideal_moisture": {"min": 35, "max": 60},
        "suitable_soils": ["loamy", "clay loam"],
        "irrigation_needs": "Medium",
        "growth_season": "5-6 months",
        "critical_temp_high": 30,
        "critical_temp_low": -5
    },
    "Apple": {
        "ideal_temperature": {"min": 10, "max": 24},
        "ideal_humidity": {"min": 50, "max": 75},
        "ideal_rainfall": {"min": 40, "max": 100},
        "ideal_moisture": {"min": 50, "max": 75},
        "suitable_soils": ["loamy", "clay loam"],
        "irrigation_needs": "Medium",
        "growth_season": "Perennial",
        "critical_temp_high": 35,
        "critical_temp_low": -10
    },
    "Grape": {
        "ideal_temperature": {"min": 15, "max": 28},
        "ideal_humidity": {"min": 40, "max": 70},
        "ideal_rainfall": {"min": 20, "max": 60},
        "ideal_moisture": {"min": 40, "max": 65},
        "suitable_soils": ["sandy loam", "loamy"],
        "irrigation_needs": "Low-Medium",
        "growth_season": "Perennial",
        "critical_temp_high": 35,
        "critical_temp_low": -15
    }
}


class CropSuitabilityAnalyzer:
    """Analyzes crop suitability for given conditions"""
    
    @staticmethod
    def analyze_suitability(crop_name, temperature, humidity, rainfall, soil_type, moisture):
        """
        Analyze crop suitability for given conditions
        Returns: {suitability_score, assessment, factors}
        """
        crop_name = crop_name.strip().title()
        
        if crop_name not in CROP_PROFILES:
            return {
                "crop": crop_name,
                "suitability_score": 50,
                "assessment": "Unknown crop",
                "factors": [],
                "recommendation": "Crop not in database. Check spelling or refer to local agricultural office."
            }
        
        profile = CROP_PROFILES[crop_name]
        score = 100
        factors = []
        green_factors = []
        
        # Analyze temperature
        temp_status = CropSuitabilityAnalyzer._analyze_temperature(
            temperature, profile, crop_name
        )
        score += temp_status["points"]
        if temp_status["points"] < 0:
            factors.append(temp_status["message"])
        else:
            green_factors.append(temp_status["message"])
        
        # Analyze humidity
        humidity_status = CropSuitabilityAnalyzer._analyze_humidity(
            humidity, profile, crop_name
        )
        score += humidity_status["points"]
        if humidity_status["points"] < 0:
            factors.append(humidity_status["message"])
        else:
            green_factors.append(humidity_status["message"])
        
        # Analyze rainfall
        rainfall_status = CropSuitabilityAnalyzer._analyze_rainfall(
            rainfall, profile, crop_name
        )
        score += rainfall_status["points"]
        if rainfall_status["points"] < 0:
            factors.append(rainfall_status["message"])
        else:
            green_factors.append(rainfall_status["message"])
        
        # Analyze soil type
        soil_status = CropSuitabilityAnalyzer._analyze_soil(
            soil_type, profile, crop_name
        )
        score += soil_status["points"]
        if soil_status["points"] < 0:
            factors.append(soil_status["message"])
        else:
            green_factors.append(soil_status["message"])
        
        # Analyze moisture
        moisture_status = CropSuitabilityAnalyzer._analyze_moisture(
            moisture, profile, crop_name
        )
        score += moisture_status["points"]
        if moisture_status["points"] < 0:
            factors.append(moisture_status["message"])
        else:
            green_factors.append(moisture_status["message"])
        
        # Clamp score 0-100
        score = max(0, min(100, score))
        
        # Determine assessment level
        if score >= 85:
            assessment = "Excellent - Highly Suitable"
            color = "excellent"
        elif score >= 70:
            assessment = "Good - Suitable"
            color = "good"
        elif score >= 50:
            assessment = "Fair - Moderately Suitable (Monitor conditions)"
            color = "fair"
        elif score >= 30:
            assessment = "Poor - Less Suitable (Increased risk)"
            color = "poor"
        else:
            assessment = "Critical - Not Recommended (High risk)"
            color = "critical"
        
        recommendation = CropSuitabilityAnalyzer._generate_suitability_recommendation(
            score, factors, green_factors, crop_name, profile
        )
        
        return {
            "crop": crop_name,
            "suitability_score": score,
            "assessment": assessment,
            "assessment_color": color,
            "green_factors": green_factors,
            "risk_factors": factors,
            "recommendation": recommendation,
            "ideal_conditions": profile
        }
    
    @staticmethod
    def _analyze_temperature(temp, profile, crop_name):
        """Analyze if temperature is suitable"""
        ideal = profile["ideal_temperature"]
        critical_high = profile.get("critical_temp_high", ideal["max"] + 10)
        critical_low = profile.get("critical_temp_low", ideal["min"] - 10)
        
        if temp >= critical_high:
            return {"points": -20, "message": f"Temperature {temp}°C is CRITICAL (above {critical_high}°C)"}
        elif temp > ideal["max"]:
            return {"points": -15, "message": f"Temperature {temp}°C is above ideal ({ideal['max']}°C max)"}
        elif temp < critical_low:
            return {"points": -20, "message": f"Temperature {temp}°C is CRITICAL (below {critical_low}°C)"}
        elif temp < ideal["min"]:
            return {"points": -10, "message": f"Temperature {temp}°C is below ideal ({ideal['min']}°C min)"}
        elif ideal["min"] <= temp <= ideal["max"]:
            return {"points": 5, "message": f"Temperature {temp}°C is ideal for {crop_name}"}
        else:
            return {"points": 0, "message": f"Temperature {temp}°C is acceptable"}
    
    @staticmethod
    def _analyze_humidity(humidity, profile, crop_name):
        """Analyze if humidity is suitable"""
        ideal = profile["ideal_humidity"]
        
        if humidity > 85:
            return {"points": -10, "message": f"Humidity {humidity}% is very high (disease risk)"}
        elif humidity > ideal["max"]:
            return {"points": -5, "message": f"Humidity {humidity}% exceeds ideal ({ideal['max']}%)"}
        elif humidity < 20:
            return {"points": -15, "message": f"Humidity {humidity}% is critically low (stress risk)"}
        elif humidity < ideal["min"]:
            return {"points": -5, "message": f"Humidity {humidity}% is below ideal ({ideal['min']}%)"}
        elif ideal["min"] <= humidity <= ideal["max"]:
            return {"points": 5, "message": f"Humidity {humidity}% is ideal for {crop_name}"}
        else:
            return {"points": 0, "message": f"Humidity {humidity}% is acceptable"}
    
    @staticmethod
    def _analyze_rainfall(rainfall, profile, crop_name):
        """Analyze if rainfall probability is suitable"""
        ideal = profile["ideal_rainfall"]
        
        if rainfall > 80:
            return {"points": -10, "message": f"Rainfall {rainfall}% probability is very high (waterlogging risk)"}
        elif rainfall > ideal["max"]:
            return {"points": -5, "message": f"Rainfall {rainfall}% exceeds ideal ({ideal['max']}%)"}
        elif rainfall == 0:
            return {"points": -10, "message": "No rainfall expected - irrigation essential"}
        elif rainfall < ideal["min"]:
            return {"points": -5, "message": f"Rainfall {rainfall}% is below ideal ({ideal['min']}%)"}
        elif ideal["min"] <= rainfall <= ideal["max"]:
            return {"points": 5, "message": f"Rainfall {rainfall}% is ideal for {crop_name}"}
        else:
            return {"points": 0, "message": f"Rainfall {rainfall}% is acceptable"}
    
    @staticmethod
    def _analyze_soil(soil_type, profile, crop_name):
        """Analyze if soil type is suitable"""
        soil_type_lower = soil_type.strip().lower()
        suitable = profile["suitable_soils"]
        suitable_lower = [s.lower() for s in suitable]
        
        if soil_type_lower in suitable_lower:
            return {"points": 5, "message": f"{soil_type} soil is suitable for {crop_name}"}
        else:
            return {"points": -8, "message": f"{soil_type} soil is not ideal. Suitable: {', '.join(suitable)}"}
    
    @staticmethod
    def _analyze_moisture(moisture, profile, crop_name):
        """Analyze if soil moisture is suitable"""
        moisture_text = str(moisture).strip().lower()
        ideal = profile["ideal_moisture"]
        
        # Parse moisture level
        if moisture_text in ["low", "dry", "very low"]:
            moisture_value = 25
        elif moisture_text in ["medium", "moderate", "normal"]:
            moisture_value = 55
        elif moisture_text in ["high", "good", "wet", "moist", "adequate"]:
            moisture_value = 75
        else:
            # Try to parse as number
            try:
                moisture_value = float(moisture_text)
            except ValueError:
                moisture_value = 55
        
        if moisture_value < ideal["min"]:
            return {"points": -10, "message": f"Soil moisture is {moisture_text} (below ideal)"}
        elif moisture_value > ideal["max"]:
            return {"points": -8, "message": f"Soil moisture is {moisture_text} (above ideal, risk of waterlogging)"}
        elif ideal["min"] <= moisture_value <= ideal["max"]:
            return {"points": 5, "message": f"Soil moisture {moisture_text} is ideal for {crop_name}"}
        else:
            return {"points": 0, "message": f"Soil moisture {moisture_text} is acceptable"}
    
    @staticmethod
    def _generate_suitability_recommendation(score, risk_factors, green_factors, crop_name, profile):
        """Generate specific recommendation based on suitability"""
        if score >= 85:
            return f"{crop_name} is highly recommended for current conditions. Proceed with normal farm practices."
        elif score >= 70:
            return f"{crop_name} is suitable. Monitor conditions closely and follow recommended management practices."
        elif score >= 50:
            return f"{crop_name} can be grown but requires careful management. Address these concerns: {', '.join(risk_factors[:2])}"
        elif score >= 30:
            return f"{crop_name} is challenging for these conditions. Consider: 1) Using resistant varieties 2) Modifying inputs 3) Growing an alternative crop"
        else:
            return f"{crop_name} is NOT recommended for current conditions. Consider growing: Wheat, Corn, or other crops suitable for {profile.get('growing_season', 'current season')}"


class AdvancedRiskAnalyzer:
    """Advanced risk categorization with detailed breakdown"""
    
    RISK_CATEGORIES = {
        "temperature_stress": {
            "name": "Temperature Stress",
            "icon": "fa-fire",
            "critical_thresholds": {"high": 38, "low": 5}
        },
        "water_stress": {
            "name": "Water Stress (Drought/Flood)",
            "icon": "fa-droplet",
            "critical_thresholds": {"high_rainfall": 80, "low_rainfall": 5, "low_moisture": 30}
        },
        "disease_risk": {
            "name": "Disease Risk",
            "icon": "fa-virus",
            "critical_thresholds": {"high_humidity": 85, "wet_conditions": 70}
        },
        "pest_pressure": {
            "name": "Pest Pressure",
            "icon": "fa-bug",
            "critical_thresholds": {"warm_season": 25, "humid": 70}
        },
        "soil_condition": {
            "name": "Soil Condition Issues",
            "icon": "fa-earth-asia",
            "critical_thresholds": {"extreme_moisture": 80, "low_moisture": 20}
        },
        "wind_damage": {
            "name": "Wind Damage Risk",
            "icon": "fa-wind",
            "critical_thresholds": {"strong_wind": 8}
        }
    }
    
    @staticmethod
    def analyze_detailed_risks(crop, soil_type, temperature, humidity, rainfall, moisture, wind_speed):
        """Analyze all risk categories with detailed breakdown"""
        risks = {}
        total_risk_score = 0
        
        # Temperature stress analysis
        temp_risk = AdvancedRiskAnalyzer._analyze_temperature_risk(temperature, crop)
        risks["temperature_stress"] = temp_risk
        total_risk_score += temp_risk["score"]
        
        # Water stress analysis
        water_risk = AdvancedRiskAnalyzer._analyze_water_stress(rainfall, moisture, soil_type)
        risks["water_stress"] = water_risk
        total_risk_score += water_risk["score"]
        
        # Disease risk analysis
        disease_risk = AdvancedRiskAnalyzer._analyze_disease_risk(humidity, rainfall, crop)
        risks["disease_risk"] = disease_risk
        total_risk_score += disease_risk["score"]
        
        # Pest risk analysis
        pest_risk = AdvancedRiskAnalyzer._analyze_pest_risk(temperature, humidity, crop)
        risks["pest_pressure"] = pest_risk
        total_risk_score += pest_risk["score"]
        
        # Soil condition analysis
        soil_risk = AdvancedRiskAnalyzer._analyze_soil_risk(moisture, soil_type, rainfall)
        risks["soil_condition"] = soil_risk
        total_risk_score += soil_risk["score"]
        
        # Wind damage risk
        wind_risk = AdvancedRiskAnalyzer._analyze_wind_risk(wind_speed)
        risks["wind_damage"] = wind_risk
        total_risk_score += wind_risk["score"]
        
        # Calculate average risk level
        avg_risk_score = total_risk_score / len(risks) if risks else 0
        
        return {
            "categories": risks,
            "overall_risk_score": min(100, max(0, avg_risk_score)),
            "risk_summary": AdvancedRiskAnalyzer._generate_risk_summary(risks)
        }
    
    @staticmethod
    def _analyze_temperature_risk(temperature, crop):
        """Analyze temperature-specific risks"""
        score = 0
        issues = []
        
        if temperature >= 40:
            score = 90
            issues.append("Critical heat stress - crop survival at risk")
        elif temperature >= 38:
            score = 70
            issues.append("Extreme heat - rapid crop stress and high evaporation")
        elif temperature >= 34:
            score = 40
            issues.append("High temperature - increased irrigation needs")
        elif temperature <= 0:
            score = 80
            issues.append("Freezing conditions - crop damage likely")
        elif temperature <= 5:
            score = 50
            issues.append("Low temperature - slow growth and development")
        
        return {
            "score": score,
            "level": "Critical" if score >= 70 else "High" if score >= 40 else "Low",
            "issues": issues,
            "current_value": f"{temperature}°C"
        }
    
    @staticmethod
    def _analyze_water_stress(rainfall, moisture, soil_type):
        """Analyze drought and waterlogging risks"""
        score = 0
        issues = []
        
        # Drought risk
        if rainfall == 0 and moisture.lower() in ["low", "dry"]:
            score = 80
            issues.append("HIGH DROUGHT RISK - No rain and low soil moisture")
        elif rainfall < 20 and moisture.lower() in ["low", "medium"]:
            score = 60
            issues.append("Moderate drought risk - Limited water availability")
        
        # Waterlogging risk
        if rainfall > 75:
            score = max(score, 60)
            issues.append("HIGH WATERLOGGING RISK - Heavy rain expected")
            if soil_type.lower() == "clay":
                score = min(100, score + 20)
                issues.append("Clay soil will retain excess water - drainage critical")
        
        return {
            "score": score,
            "level": "Critical" if score >= 70 else "High" if score >= 40 else "Low",
            "issues": issues,
            "current_status": f"Rainfall: {rainfall}%, Moisture: {moisture}, Soil: {soil_type}"
        }
    
    @staticmethod
    def _analyze_disease_risk(humidity, rainfall, crop):
        """Analyze disease risk conditions"""
        score = 0
        issues = []
        
        if humidity >= 85 and rainfall > 50:
            score = 85
            issues.append("CRITICAL DISEASE CONDITIONS - High humidity + rain = fungal explosion risk")
        elif humidity >= 85:
            score = 70
            issues.append("High humidity creates fungal disease environment")
        elif rainfall > 70:
            score = 60
            issues.append("Heavy rain increases pathogen spread risk")
        elif humidity >= 75 and rainfall > 30:
            score = 50
            issues.append("Moderate disease risk - Monitor leaf health")
        
        return {
            "score": score,
            "level": "Critical" if score >= 70 else "High" if score >= 40 else "Low",
            "issues": issues,
            "current_status": f"Humidity: {humidity}%, Rainfall: {rainfall}%"
        }
    
    @staticmethod
    def _analyze_pest_risk(temperature, humidity, crop):
        """Analyze pest pressure"""
        score = 0
        issues = []
        
        if 20 <= temperature <= 30 and humidity > 70:
            score = 70
            issues.append("OPTIMAL PEST CONDITIONS - Warm and humid environment")
        elif 18 <= temperature <= 32:
            score = 40
            issues.append("Moderate pest activity expected")
        elif temperature < 10 or temperature > 35:
            score = 20
            issues.append("Pest activity reduced in extreme temperatures")
        
        return {
            "score": score,
            "level": "Critical" if score >= 70 else "High" if score >= 40 else "Low",
            "issues": issues,
            "current_status": f"Temperature: {temperature}°C, Humidity: {humidity}%"
        }
    
    @staticmethod
    def _analyze_soil_risk(moisture, soil_type, rainfall):
        """Analyze soil condition risks"""
        score = 0
        issues = []
        
        moisture_text = str(moisture).lower()
        if moisture_text in ["low", "dry"]:
            score = 50
            issues.append("Low soil moisture - irrigation urgently needed")
        
        if soil_type.lower() == "sandy" and moisture_text == "low":
            score = min(100, score + 30)
            issues.append("Sandy soil loses moisture rapidly - frequent irrigation required")
        
        if soil_type.lower() == "clay" and rainfall > 70:
            score = min(100, score + 25)
            issues.append("Clay soil + heavy rain = waterlogging and compaction risk")
        
        return {
            "score": score,
            "level": "Critical" if score >= 70 else "High" if score >= 40 else "Low",
            "issues": issues,
            "current_status": f"Moisture: {moisture}, Soil: {soil_type}"
        }
    
    @staticmethod
    def _analyze_wind_risk(wind_speed):
        """Analyze wind damage risk"""
        score = 0
        issues = []
        
        if wind_speed >= 12:
            score = 90
            issues.append("CRITICAL WIND - Crop lodging and damage likely")
        elif wind_speed >= 10:
            score = 70
            issues.append("Strong wind - Monitor for physical damage and lodging")
        elif wind_speed >= 7:
            score = 40
            issues.append("Moderate wind - Increased transpiration and stress")
        
        return {
            "score": score,
            "level": "Critical" if score >= 70 else "High" if score >= 40 else "Low",
            "issues": issues,
            "current_value": f"{wind_speed} m/s"
        }
    
    @staticmethod
    def _generate_risk_summary(risk_categories):
        """Generate overall risk summary"""
        critical_risks = [k for k, v in risk_categories.items() if v["level"] == "Critical"]
        high_risks = [k for k, v in risk_categories.items() if v["level"] == "High"]
        
        if critical_risks:
            return f"CRITICAL: {len(critical_risks)} risk categories require immediate action"
        elif high_risks:
            return f"HIGH RISK: {len(high_risks)} categories need attention"
        else:
            return "Conditions are manageable with routine monitoring"
