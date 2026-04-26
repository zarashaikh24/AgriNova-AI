import sqlite3

conn = sqlite3.connect('farmer.db')
cursor = conn.cursor()

# 1. Farmers table
cursor.execute('''
CREATE TABLE IF NOT EXISTS farmers (
    farmer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    phone TEXT,
    village TEXT,
    district TEXT,
    state TEXT
)
''')

# 2. Lands table
cursor.execute('''
CREATE TABLE IF NOT EXISTS lands (
    land_id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id INTEGER,
    land_area REAL,
    soil_type TEXT,
    ph_value REAL,
    nitrogen REAL,
    phosphorus REAL,
    potassium REAL,
    irrigation_type TEXT,
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
)
''')

# 3. Crops table
cursor.execute('''
CREATE TABLE IF NOT EXISTS crops (
    crop_id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id INTEGER,
    crop_name TEXT,
    season TEXT,
    sowing_date TEXT,
    expected_yield REAL,
    actual_yield REAL,
    crop_status TEXT,
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
)
''')

# 4. Weather data table
cursor.execute('''
CREATE TABLE IF NOT EXISTS weather_data (
    weather_id INTEGER PRIMARY KEY AUTOINCREMENT,
    city TEXT,
    temperature REAL,
    humidity REAL,
    wind_speed REAL,
    weather_condition TEXT,
    record_date TEXT
)
''')

# 5. Market prices table
cursor.execute('''
CREATE TABLE IF NOT EXISTS market_prices (
    price_id INTEGER PRIMARY KEY AUTOINCREMENT,
    crop_name TEXT,
    market_name TEXT,
    price REAL,
    trend TEXT,
    advice TEXT,
    record_date TEXT
)
''')

# 6. Analytics table
cursor.execute('''
CREATE TABLE IF NOT EXISTS analytics (
    analytics_id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id INTEGER,
    crop_id INTEGER,
    expense REAL,
    income REAL,
    productivity REAL,
    profit REAL,
    report_date TEXT,
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
    FOREIGN KEY (crop_id) REFERENCES crops(crop_id)
)
''')

cursor.execute("""
CREATE TABLE IF NOT EXISTS crop_recommendation_rules (
    rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    crop_name TEXT NOT NULL,
    soil_type TEXT NOT NULL,
    season TEXT NOT NULL,
    water_availability TEXT NOT NULL,
    min_land_size REAL NOT NULL,
    max_land_size REAL NOT NULL,
    min_budget REAL NOT NULL,
    max_budget REAL NOT NULL,
    suitability_score INTEGER NOT NULL,
    profit_level TEXT,
    risk_level TEXT,
    recommendation_reason TEXT
)
""")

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
    analyzed_at TEXT,
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
)
""")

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
    created_at TEXT,
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
)
""")

cursor.execute("DELETE FROM crop_recommendation_rules")
cursor.executemany("""
INSERT INTO crop_recommendation_rules 
(crop_name, soil_type, season, water_availability, min_land_size, max_land_size, min_budget, max_budget, suitability_score, profit_level, risk_level, recommendation_reason)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", [
('Soybean', 'Black', 'Kharif', 'Medium', 1.0, 10.0, 10000, 50000, 89, 'High', 'Medium', 'Best suited for black soil in kharif season with medium water availability'),
('Cotton', 'Black', 'Kharif', 'High', 2.0, 15.0, 20000, 80000, 92, 'High', 'Medium', 'Cotton performs well in black soil with high water availability'),
('Wheat', 'Loamy', 'Rabi', 'Medium', 1.0, 12.0, 12000, 45000, 87, 'Medium', 'Low', 'Wheat is suitable for loamy soil during rabi season'),
('Rice', 'Clay', 'Kharif', 'High', 1.0, 20.0, 15000, 70000, 94, 'High', 'Medium', 'Rice grows best in clay soil with high water availability')
])

conn.commit()
conn.close()

print("Database tables created successfully!")
