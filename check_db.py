import sqlite3

conn = sqlite3.connect('farmer.db')
cursor = conn.cursor()

cursor.execute("SELECT * FROM users")

data = cursor.fetchall()

for row in data:
    print(row)

conn.close()