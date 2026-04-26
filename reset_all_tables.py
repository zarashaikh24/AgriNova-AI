import sqlite3

conn = sqlite3.connect('farmer.db')
cursor = conn.cursor()

# DROP ALL TABLES (only main ones)
cursor.execute("DROP TABLE IF EXISTS analytics")
cursor.execute("DROP TABLE IF EXISTS market_prices")
cursor.execute("DROP TABLE IF EXISTS weather_data")
cursor.execute("DROP TABLE IF EXISTS crops")
cursor.execute("DROP TABLE IF EXISTS lands")
cursor.execute("DROP TABLE IF EXISTS farmers")

conn.commit()
conn.close()

print("All tables deleted successfully!")