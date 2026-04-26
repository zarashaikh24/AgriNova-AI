"""
Pest and Disease Knowledge Base for AgriSense AI
Provides comprehensive disease and pest information for farmers
"""

import json
import sqlite3
from datetime import datetime

# Comprehensive Disease Database
DISEASE_DATABASE = {
    "Tomato": [
        {
            "id": "tomato_early_blight",
            "name": "Early Blight",
            "scientific_name": "Alternaria solani",
            "type": "Fungal Disease",
            "severity": "High",
            "symptoms": [
                "Brown spots with concentric rings on lower leaves",
                "Spots start yellow and become brown with dark center",
                "Leaf yellowing and premature defoliation",
                "Spots may appear on stems and fruits"
            ],
            "conditions": {
                "temperature": "18-26°C optimal",
                "humidity": "High humidity (>80%)",
                "rainfall": "Wet conditions favor spread",
                "season": "Late spring to fall"
            },
            "management": [
                "Remove infected lower leaves early",
                "Improve air circulation - prune excess foliage",
                "Water at base, avoid wetting leaves",
                "Apply copper or sulfur fungicides",
                "Crop rotation - avoid planting on infected fields",
                "Use resistant varieties if available"
            ],
            "prevention": [
                "Use disease-free seed",
                "Maintain proper plant spacing",
                "Mulch to prevent soil splash",
                "Monitor plants regularly from bottom up",
                "Dispose of infected plant material"
            ]
        },
        {
            "id": "tomato_late_blight",
            "name": "Late Blight",
            "scientific_name": "Phytophthora infestans",
            "type": "Fungal Disease",
            "severity": "Critical",
            "symptoms": [
                "Water-soaked spots on leaves (often brown or purple)",
                "White mold on underside of leaves",
                "Brown spots on stems",
                "Rapid leaf collapse and plant death",
                "Fruit rot - brown, greasy spots"
            ],
            "conditions": {
                "temperature": "10-20°C (cooler season)",
                "humidity": "Very high humidity (>90%)",
                "rainfall": "Heavy rain or persistent moisture",
                "season": "Late season, fall"
            },
            "management": [
                "Remove affected leaves and fruits immediately",
                "Apply copper-based fungicides",
                "Use mancozeb or chlorothalonil",
                "Improve drainage and air circulation",
                "Stake or trellis for better airflow",
                "Remove entire plant if heavily infected"
            ],
            "prevention": [
                "Use resistant varieties (especially for late season)",
                "Avoid overhead watering",
                "Space plants widely for air circulation",
                "Monitor weather - treat prophylactically before rain",
                "Remove volunteer potatoes (disease host)"
            ]
        },
        {
            "id": "tomato_bacterial_spot",
            "name": "Bacterial Spot",
            "scientific_name": "Xanthomonas species",
            "type": "Bacterial Disease",
            "severity": "Medium",
            "symptoms": [
                "Small, dark, greasy spots on leaves",
                "Yellow halo around spots",
                "Spots may merge and cause necrosis",
                "Brown sunken spots on fruit",
                "Can defoliate plant"
            ],
            "conditions": {
                "temperature": "24-30°C optimal",
                "humidity": "High humidity and free moisture",
                "rainfall": "Spread by rain splash",
                "season": "Warm, wet season"
            },
            "management": [
                "Remove infected leaves and fruits",
                "Apply copper bactericides early",
                "Improve drainage and airflow",
                "Avoid overhead watering",
                "Prune lower leaves",
                "Use resistant varieties if available"
            ],
            "prevention": [
                "Use disease-free seed",
                "Sanitize tools and equipment",
                "Rotate crops",
                "Avoid working in wet fields",
                "Monitor for early symptoms",
                "Wide plant spacing"
            ]
        }
    ],
    "Potato": [
        {
            "id": "potato_late_blight",
            "name": "Late Blight",
            "scientific_name": "Phytophthora infestans",
            "type": "Fungal Disease",
            "severity": "Critical",
            "symptoms": [
                "Water-soaked spots on leaves, brown or purplish",
                "White mold on leaf underside",
                "Rapid spread - can kill plant in days",
                "Brown or black tuber rot (dry or wet rot)",
                "Putrid smell from infected tubers"
            ],
            "conditions": {
                "temperature": "12-18°C (cool season)",
                "humidity": "Very high humidity (>90%)",
                "rainfall": "Heavy rain, fog, or dew for 12+ hours",
                "season": "Late season (August-September)"
            },
            "management": [
                "Scout regularly - early detection critical",
                "Apply fungicides preventively",
                "Use mancozeb, chlorothalonil, or metalaxyl",
                "Remove and destroy infected plants",
                "Improve drainage",
                "Hill soil to prevent tuber exposure"
            ],
            "prevention": [
                "Use resistant varieties (essential for late blight regions)",
                "Use seed potatoes from disease-free source",
                "Rotate crops (3-4 year rotation)",
                "Remove cull piles and volunteer plants",
                "Monitor weather for blight conditions",
                "Adequate plant spacing"
            ]
        },
        {
            "id": "potato_early_blight",
            "name": "Early Blight",
            "scientific_name": "Alternaria species",
            "type": "Fungal Disease",
            "severity": "Medium",
            "symptoms": [
                "Brown spots with concentric rings on lower leaves",
                "Spots start on older foliage first",
                "Yellow halo around spots",
                "Premature leaf drop",
                "Tubers rarely affected"
            ],
            "conditions": {
                "temperature": "24-30°C",
                "humidity": "High humidity",
                "rainfall": "Wet conditions",
                "season": "Mid-season"
            },
            "management": [
                "Remove infected lower leaves",
                "Apply copper or mancozeb fungicides",
                "Improve air circulation",
                "Mulch to prevent soil splash",
                "Remove cull piles"
            ],
            "prevention": [
                "Rotate crops annually",
                "Use resistant varieties",
                "Adequate spacing",
                "Avoid overhead watering",
                "Monitor from bottom up"
            ]
        }
    ],
    "Corn": [
        {
            "id": "corn_leaf_spot",
            "name": "Leaf Spot (Gray Leaf Spot/Northern Leaf Blight)",
            "scientific_name": "Cercospora/Setosphaeria",
            "type": "Fungal Disease",
            "severity": "High",
            "symptoms": [
                "Gray or tan spots on leaves",
                "Spots elongated, parallel to leaf veins",
                "Red or dark brown border",
                "Spots may coalesce",
                "Lower leaves affected first",
                "Can cause early senescence"
            ],
            "conditions": {
                "temperature": "18-25°C (gray leaf spot), 15-25°C (NLB)",
                "humidity": "High humidity required",
                "rainfall": "Wet conditions favor spread",
                "season": "Mid to late season"
            },
            "management": [
                "Use resistant hybrids",
                "Apply fungicides if disease develops",
                "Remove infected crop residue after harvest",
                "Improve air circulation - reduce planting density if needed",
                "Crop rotation (2-year minimum)"
            ],
            "prevention": [
                "Choose resistant varieties",
                "Bury or remove residue",
                "Adequate spacing",
                "Avoid continuous corn",
                "Scout fields regularly",
                "Monitor weather conditions"
            ]
        }
    ],
    "Apple": [
        {
            "id": "apple_scab",
            "name": "Apple Scab",
            "scientific_name": "Venturia inaequalis",
            "type": "Fungal Disease",
            "severity": "High",
            "symptoms": [
                "Olive-green spots on leaves",
                "Spots become brown and scabby",
                "Dark, scabby lesions on fruit",
                "Cracked or corky appearance on fruit",
                "Severe defoliation possible",
                "Distorted fruit growth"
            ],
            "conditions": {
                "temperature": "10-21°C optimal",
                "humidity": "High humidity essential",
                "rainfall": "Infection requires wet leaves for 9+ hours",
                "season": "Spring through summer"
            },
            "management": [
                "Apply sulfur or captan fungicides",
                "Use resistant varieties",
                "Prune infected branches",
                "Thin tree canopy for air circulation",
                "Remove fallen leaves",
                "Apply oil-based sprays in dormant season"
            ],
            "prevention": [
                "Plant resistant varieties",
                "Adequate tree spacing",
                "Avoid overhead irrigation",
                "Remove infected plant material",
                "Monitor in spring when conditions favor infection",
                "Consider preventive spray program"
            ]
        },
        {
            "id": "apple_black_rot",
            "name": "Black Rot",
            "scientific_name": "Botryosphaeria obtusa",
            "type": "Fungal Disease",
            "severity": "Medium",
            "symptoms": [
                "Large, irregular black lesions on fruit",
                "Concentric rings on lesions",
                "Black cankers on branches",
                "Twig dieback",
                "Sunken fruit spots"
            ],
            "conditions": {
                "temperature": "20-27°C optimal for fruit rot",
                "humidity": "High humidity favors infection",
                "rainfall": "Warm, wet conditions",
                "season": "Late spring through fall"
            },
            "management": [
                "Prune out infected branches and cankers",
                "Remove mummified fruit",
                "Apply protective fungicides",
                "Improve air circulation",
                "Avoid overhead watering"
            ],
            "prevention": [
                "Maintain tree health with proper nutrition",
                "Prune to reduce canker formation",
                "Remove dead wood promptly",
                "Avoid mechanical injury to trees",
                "Apply wound dressing to large pruning cuts",
                "Improve drainage"
            ]
        }
    ],
    "Grape": [
        {
            "id": "grape_black_rot",
            "name": "Black Rot",
            "scientific_name": "Guignardia bidwellii",
            "type": "Fungal Disease",
            "severity": "Critical",
            "symptoms": [
                "Brown spots on leaves with concentric rings",
                "Black, mummified fruit",
                "Shriveled berries on cluster",
                "Dark spots on green stems",
                "Cankers on canes"
            ],
            "conditions": {
                "temperature": "15-27°C",
                "humidity": "High humidity (>80%)",
                "rainfall": "Infection from spring through summer",
                "season": "Growing season"
            },
            "management": [
                "Remove infected grape clusters immediately",
                "Prune out infected canes and cankers",
                "Apply sulfur or mancozeb fungicides",
                "Improve air circulation with pruning",
                "Remove fallen berries and leaves"
            ],
            "prevention": [
                "Dormant spray with lime sulfur",
                "Maintain open canopy for air circulation",
                "Remove wild grapes (alternative host)",
                "Roof-prune to direct water away",
                "Use resistant rootstocks if available"
            ]
        }
    ]
}

# Pest Database
PEST_DATABASE = {
    "Tomato": [
        {
            "id": "tomato_spider_mite",
            "name": "Two-Spotted Spider Mite",
            "scientific_name": "Tetranychus urticae",
            "type": "Arachnid Pest",
            "severity": "High",
            "symptoms": [
                "Fine webbing on leaf undersides",
                "Yellow stippling on leaves",
                "Bronzing of leaves",
                "Leaf curl and drop",
                "Plant weakness",
                "Fine silk-like webbing visible"
            ],
            "conditions": {
                "temperature": "20-30°C (optimal)",
                "humidity": "Low humidity favors mites",
                "rainfall": "Dry conditions increase populations",
                "season": "Hot months"
            },
            "management": [
                "Spray with water to remove mites",
                "Apply neem oil or sulfur",
                "Use miticide if severe",
                "Maintain higher humidity",
                "Remove heavily infested leaves",
                "Introduce predatory mites if available"
            ],
            "prevention": [
                "Monitor plants regularly",
                "Avoid over-fertilizing with nitrogen",
                "Maintain adequate irrigation",
                "Remove weeds that harbor mites",
                "Avoid dusty field conditions",
                "Encourage natural predators"
            ]
        }
    ],
    "Potato": [
        {
            "id": "potato_colorado_beetle",
            "name": "Colorado Potato Beetle",
            "scientific_name": "Leptinotarsa decemlineata",
            "type": "Insect Pest",
            "severity": "Critical",
            "symptoms": [
                "Yellow and black striped adult beetles on plants",
                "Orange egg clusters on leaf undersides",
                "Yellow larvae with black spots",
                "Severe leaf defoliation",
                "Weakened plants",
                "Can cause complete crop loss"
            ],
            "conditions": {
                "temperature": "15-30°C (active)",
                "humidity": "Moderate humidity",
                "rainfall": "N/A",
                "season": "Growing season (spring through fall)"
            },
            "management": [
                "Hand-pick beetles and egg clusters early",
                "Apply spinosad or pyrethrin insecticides",
                "Use imidacloprid or other neonicotinoids",
                "Rotate crops away from potato",
                "Use resistant potato varieties"
            ],
            "prevention": [
                "Scout fields starting at emergence",
                "Plant trap crops (attractant plants)",
                "Use row covers early season",
                "Eliminate alternate hosts (nightshades)",
                "Crop rotation (at least 2-3 years)",
                "Maintain field hygiene"
            ]
        }
    ]
}


class KnowledgeBase:
    """Knowledge base for diseases and pests"""
    
    @staticmethod
    def get_diseases_for_crop(crop_name):
        """Get all diseases for a specific crop"""
        return DISEASE_DATABASE.get(crop_name, [])
    
    @staticmethod
    def get_disease_by_id(disease_id):
        """Get detailed info about a specific disease"""
        for crop, diseases in DISEASE_DATABASE.items():
            for disease in diseases:
                if disease["id"] == disease_id:
                    return disease
        return None
    
    @staticmethod
    def get_pests_for_crop(crop_name):
        """Get all pests for a specific crop"""
        return PEST_DATABASE.get(crop_name, [])
    
    @staticmethod
    def get_pest_by_id(pest_id):
        """Get detailed info about a specific pest"""
        for crop, pests in PEST_DATABASE.items():
            for pest in pests:
                if pest["id"] == pest_id:
                    return pest
        return None
    
    @staticmethod
    def get_all_crops():
        """Get list of crops with disease/pest data"""
        crops = list(DISEASE_DATABASE.keys())
        return sorted(list(set(crops)))
    
    @staticmethod
    def search_by_symptom(symptom_keyword):
        """Search diseases by symptom keyword"""
        results = []
        keyword_lower = symptom_keyword.lower()
        
        for crop, diseases in DISEASE_DATABASE.items():
            for disease in diseases:
                for symptom in disease.get("symptoms", []):
                    if keyword_lower in symptom.lower():
                        results.append({
                            "crop": crop,
                            "disease": disease["name"],
                            "disease_id": disease["id"],
                            "matching_symptom": symptom
                        })
        
        return results
    
    @staticmethod
    def get_high_severity_diseases():
        """Get all high/critical severity diseases"""
        results = []
        for crop, diseases in DISEASE_DATABASE.items():
            for disease in diseases:
                if disease["severity"] in ["High", "Critical"]:
                    results.append({
                        "crop": crop,
                        "disease": disease["name"],
                        "severity": disease["severity"]
                    })
        return results


# Global knowledge base instance
knowledge_base = KnowledgeBase()
