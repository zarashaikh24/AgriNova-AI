import sqlite3

conn = sqlite3.connect('farmer.db')
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    email TEXT,
    password TEXT
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS analytics (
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

print("Database created successfully!")