import sqlite3

conn = sqlite3.connect('farmer.db')
cursor = conn.cursor()

# Optional: clear old sample data first
cursor.execute("DELETE FROM analytics")
cursor.execute("DELETE FROM market_prices")
cursor.execute("DELETE FROM weather_data")
cursor.execute("DELETE FROM crops")
cursor.execute("DELETE FROM lands")
cursor.execute("DELETE FROM farmers")

# Reset auto increment counters
cursor.execute("DELETE FROM sqlite_sequence WHERE name='analytics'")
cursor.execute("DELETE FROM sqlite_sequence WHERE name='market_prices'")
cursor.execute("DELETE FROM sqlite_sequence WHERE name='weather_data'")
cursor.execute("DELETE FROM sqlite_sequence WHERE name='crops'")
cursor.execute("DELETE FROM sqlite_sequence WHERE name='lands'")
cursor.execute("DELETE FROM sqlite_sequence WHERE name='farmers'")

# -------------------------
# 1. FARMERS TABLE (10 rows)
# -------------------------
farmers_data = [
    ('Ramesh', 'ramesh@gmail.com', '9876543210', 'Pune', 'Pune', 'Maharashtra'),
    ('Suresh', 'suresh@gmail.com', '9876500000', 'Nashik', 'Nashik', 'Maharashtra'),
    ('Amit', 'amit@gmail.com', '9876511111', 'Nagpur', 'Nagpur', 'Maharashtra'),
    ('Rahul', 'rahul@gmail.com', '9876522222', 'Aurangabad', 'Aurangabad', 'Maharashtra'),
    ('Vikas', 'vikas@gmail.com', '9876533333', 'Kolhapur', 'Kolhapur', 'Maharashtra'),
    ('Mahesh', 'mahesh@gmail.com', '9876544444', 'Satara', 'Satara', 'Maharashtra'),
    ('Ganesh', 'ganesh@gmail.com', '9876555555', 'Solapur', 'Solapur', 'Maharashtra'),
    ('Rohit', 'rohit@gmail.com', '9876566666', 'Jalgaon', 'Jalgaon', 'Maharashtra'),
    ('Kiran', 'kiran@gmail.com', '9876577777', 'Amravati', 'Amravati', 'Maharashtra'),
    ('Mohan', 'mohan@gmail.com', '9876588888', 'Latur', 'Latur', 'Maharashtra')
]

cursor.executemany("""
INSERT INTO farmers (name, email, phone, village, district, state)
VALUES (?, ?, ?, ?, ?, ?)
""", farmers_data)

# -----------------------
# 2. LANDS TABLE (10 rows)
# -----------------------
lands_data = [
    (1, 2.5, 'Loamy', 6.5, 50, 30, 20, 'Drip'),
    (2, 3.0, 'Clay', 7.2, 40, 25, 15, 'Canal'),
    (3, 1.8, 'Sandy', 6.8, 35, 20, 18, 'Sprinkler'),
    (4, 4.0, 'Loamy', 6.9, 55, 28, 22, 'Drip'),
    (5, 2.2, 'Clay', 7.0, 42, 26, 17, 'Canal'),
    (6, 3.5, 'Sandy', 6.4, 38, 19, 16, 'Sprinkler'),
    (7, 2.8, 'Loamy', 6.7, 52, 29, 21, 'Drip'),
    (8, 3.1, 'Clay', 7.1, 44, 24, 18, 'Canal'),
    (9, 1.9, 'Sandy', 6.3, 36, 18, 15, 'Sprinkler'),
    (10, 2.7, 'Loamy', 6.6, 48, 27, 20, 'Drip')
]

cursor.executemany("""
INSERT INTO lands (farmer_id, land_area, soil_type, ph_value, nitrogen, phosphorus, potassium, irrigation_type)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)
""", lands_data)

# -----------------------
# 3. CROPS TABLE (10 rows)
# -----------------------
crops_data = [
    (1, 'Wheat', 'Rabi', '2025-01-10', 20, 18, 'Growing'),
    (2, 'Rice', 'Kharif', '2025-06-15', 25, 22, 'Harvested'),
    (3, 'Maize', 'Kharif', '2025-06-20', 18, 16, 'Growing'),
    (4, 'Cotton', 'Kharif', '2025-07-01', 22, 19, 'Growing'),
    (5, 'Sugarcane', 'Annual', '2025-02-10', 30, 28, 'Growing'),
    (6, 'Groundnut', 'Zaid', '2025-03-05', 15, 13, 'Harvested'),
    (7, 'Soybean', 'Kharif', '2025-06-25', 19, 17, 'Growing'),
    (8, 'Barley', 'Rabi', '2025-01-18', 17, 15, 'Growing'),
    (9, 'Millet', 'Zaid', '2025-04-02', 14, 12, 'Harvested'),
    (10, 'Vegetables', 'All Season', '2025-02-28', 21, 20, 'Growing')
]

cursor.executemany("""
INSERT INTO crops (farmer_id, crop_name, season, sowing_date, expected_yield, actual_yield, crop_status)
VALUES (?, ?, ?, ?, ?, ?, ?)
""", crops_data)

# ------------------------------
# 4. WEATHER_DATA TABLE (10 rows)
# ------------------------------
weather_data = [
    ('Pune', 30, 60, 10, 'Sunny', '2025-01-01'),
    ('Nashik', 28, 70, 8, 'Cloudy', '2025-01-01'),
    ('Nagpur', 34, 55, 12, 'Sunny', '2025-01-01'),
    ('Aurangabad', 31, 65, 9, 'Partly Cloudy', '2025-01-01'),
    ('Kolhapur', 27, 80, 7, 'Rainy', '2025-01-01'),
    ('Satara', 26, 75, 6, 'Cloudy', '2025-01-01'),
    ('Solapur', 33, 50, 11, 'Sunny', '2025-01-01'),
    ('Jalgaon', 32, 58, 10, 'Clear', '2025-01-01'),
    ('Amravati', 29, 68, 8, 'Cloudy', '2025-01-01'),
    ('Latur', 35, 52, 13, 'Hot', '2025-01-01')
]

cursor.executemany("""
INSERT INTO weather_data (city, temperature, humidity, wind_speed, weather_condition, record_date)
VALUES (?, ?, ?, ?, ?, ?)
""", weather_data)

# --------------------------------
# 5. MARKET_PRICES TABLE (10 rows)
# --------------------------------
market_prices_data = [
    ('Wheat', 'APMC Pune', 2200, 'Rising', 'Good time to sell', '2025-01-01'),
    ('Rice', 'APMC Nashik', 2500, 'Stable', 'Hold stock', '2025-01-01'),
    ('Maize', 'APMC Nagpur', 2100, 'Rising', 'Sell gradually', '2025-01-01'),
    ('Cotton', 'APMC Aurangabad', 6800, 'Rising', 'Profitable market', '2025-01-01'),
    ('Sugarcane', 'APMC Kolhapur', 320, 'Stable', 'Regular sale', '2025-01-01'),
    ('Groundnut', 'APMC Satara', 5400, 'Falling', 'Wait if possible', '2025-01-01'),
    ('Soybean', 'APMC Solapur', 4300, 'Stable', 'Normal selling', '2025-01-01'),
    ('Barley', 'APMC Jalgaon', 1900, 'Rising', 'Sell now', '2025-01-01'),
    ('Millet', 'APMC Amravati', 2600, 'Rising', 'Good demand', '2025-01-01'),
    ('Vegetables', 'APMC Latur', 1800, 'Fluctuating', 'Check daily market', '2025-01-01')
]

cursor.executemany("""
INSERT INTO market_prices (crop_name, market_name, price, trend, advice, record_date)
VALUES (?, ?, ?, ?, ?, ?)
""", market_prices_data)

# ---------------------------
# 6. ANALYTICS TABLE (10 rows)
# ---------------------------
analytics_data = [
    (1, 1, 25000, 42000, 90.0, 17000, '2025-01-01'),
    (2, 2, 30000, 50000, 88.0, 20000, '2025-01-01'),
    (3, 3, 22000, 36000, 88.89, 14000, '2025-01-01'),
    (4, 4, 28000, 47000, 86.36, 19000, '2025-01-01'),
    (5, 5, 35000, 58000, 93.33, 23000, '2025-01-01'),
    (6, 6, 18000, 29000, 86.67, 11000, '2025-01-01'),
    (7, 7, 24000, 39000, 89.47, 15000, '2025-01-01'),
    (8, 8, 21000, 32000, 88.24, 11000, '2025-01-01'),
    (9, 9, 16000, 25000, 85.71, 9000, '2025-01-01'),
    (10, 10, 23000, 41000, 95.24, 18000, '2025-01-01')
]

cursor.executemany("""
INSERT INTO analytics (farmer_id, crop_id, expense, income, productivity, profit, report_date)
VALUES (?, ?, ?, ?, ?, ?, ?)
""", analytics_data)

conn.commit()
conn.close()

print("10 sample rows inserted successfully into all tables!")