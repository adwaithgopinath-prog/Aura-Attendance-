import sqlite3
import os

db_path = 'attendance.db'
if not os.path.exists(db_path):
    print("Database in root not found. Checking server directory...")
    db_path = 'server/attendance.db'

print(f"Checking database at {db_path}...")
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    print(f"Tables: {tables}")
    
    if ('users',) in tables:
        cursor.execute("SELECT username, role, status FROM users;")
        users = cursor.fetchall()
        print(f"Users found: {users}")
    else:
        print("Users table not found!")
except Exception as e:
    print(f"Error: {e}")
finally:
    conn.close()
