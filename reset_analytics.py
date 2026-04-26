import sqlite3

conn = sqlite3.connect('farmer.db')
cursor = conn.cursor()

cursor.execute("DROP TABLE IF EXISTS analytics")

cursor.execute('''
CREATE TABLE analytics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_name TEXT,
    crop TEXT,
    land_area REAL,
    expected_yield REAL,
    actual_yield REAL,
    water_used REAL,
    expense REAL,
    income REAL,
    productivity REAL,
    profit REAL
)
''')

conn.commit()
conn.close()

print("Analytics table reset successfully!")